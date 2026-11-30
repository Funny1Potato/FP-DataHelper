import contextlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import openpyxl
from openpyxl.styles import Font, PatternFill
from PyQt5.QtCore import QElapsedTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

import Datahelper
import method_process
from method_support import (
    METHOD_CANCELLED_EXIT_CODE, RESULT_PATH_ENV, SORT_SOURCE_NAME, run_script,
    should_append_columns, sort_source_sheets, write_columns,
)
from updater import Updater


ROOT = Path(__file__).resolve().parents[1]


def load_method(name):
    spec = importlib.util.spec_from_file_location("test_method", ROOT / "Methods" / name / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        patcher = patch.object(method_process, "PROGRAM_DIR", self.work)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.input = self.work / "原始文件.xlsx"
        self.input.touch()

    def method(self, name, body):
        directory = self.work / "Methods" / name
        directory.mkdir(parents=True)
        (directory / "__init__.py").write_text(
            "import json, os, sys\nfrom pathlib import Path\n"
            "params = json.loads(sys.argv[1])\n" + body,
            encoding="utf-8",
        )

    def batch(self, *methods):
        tasks = [{"method": method} for method in methods]
        tasks[0]["input_file"] = str(self.input)
        executor = Datahelper.BatchExecutor(tasks)
        self.addCleanup(self.stop_batch, executor)
        return executor

    def stop_batch(self, executor):
        executor.stop()
        self.wait(lambda: executor.job is None)

    def test_cancelled_method_stops_queue_without_reporting_failure(self):
        self.method("cancelled", f"raise SystemExit({METHOD_CANCELLED_EXIT_CODE})\n")
        executor = self.batch("cancelled", "unused")
        started, outcomes = [], []
        executor.task_started.connect(lambda index, name: started.append(name))
        executor.task_failed.connect(lambda *_: outcomes.append("failed"))
        executor.all_finished.connect(lambda: outcomes.append("finished"))
        executor.cancelled.connect(lambda: outcomes.append("cancelled"))
        executor.start()
        self.wait(lambda: outcomes)
        self.assertEqual(started, ["cancelled"])
        self.assertEqual(outcomes, ["cancelled"])

    def test_down_without_current_row_keeps_workflow_order(self):
        dialog = Datahelper.BatchDialog(["Sorter-0.1.0", "Si_Marker"])
        tasks = [{"method": "Sorter-0.1.0"}, {"method": "Si_Marker"}]
        dialog.task_queue = tasks.copy()
        dialog.update_table()
        dialog.table.setCurrentCell(-1, -1)
        dialog.move_down()
        self.assertEqual(dialog.task_queue, tasks)
        dialog.close()

    def wait(self, predicate):
        timer = QElapsedTimer()
        timer.start()
        while not predicate() and timer.elapsed() < 5000:
            QTest.qWait(10)
        self.assertTrue(predicate())

    def test_passes_structured_final_file_and_accepts_input(self):
        self.method("producer", f"""
print("请按回车", end="", flush=True)
assert input() == ""
for file in ("intermediate.xlsx", "最终.xlsx"):
    Path(file).touch()
    print("文件保存至：" + file)
Path(os.environ[{RESULT_PATH_ENV!r}]).write_text(
    json.dumps({{"output_file": "最终.xlsx"}}), encoding="utf-8"
)
print("文件保存至：intermediate.xlsx")
""")
        self.method("consumer", """
assert Path(params["File"]).name == "最终.xlsx", params
print("文件保存至：" + params["File"])
""")
        executor = self.batch("producer", "consumer")
        output, results, failures = [], [], []
        executor.output_ready.connect(output.append)
        executor.task_finished.connect(lambda index, path: results.append(Path(path)))
        executor.task_failed.connect(lambda index, error: failures.append(error))
        executor.start()
        self.wait(lambda: "请按回车" in "".join(output))
        self.assertTrue(executor.send_input(""))
        self.wait(lambda: len(results) == 2 or bool(failures))
        self.assertFalse(failures)
        self.assertEqual(results, [self.work / "最终.xlsx"] * 2)

    def test_missing_result_retries_or_skips_with_original_file(self):
        self.method("missing", 'print("no output")\n')
        self.method("consumer", """
assert Path(params["File"]).name == "原始文件.xlsx"
print("文件保存至：" + params["File"])
""")
        executor = self.batch("missing", "consumer")
        results, failures, done = [], [], []
        executor.task_finished.connect(lambda index, path: results.append((index, Path(path))))
        executor.task_failed.connect(lambda index, error: failures.append(index))
        executor.all_finished.connect(lambda: done.append(True))
        executor.start()
        self.wait(lambda: len(failures) == 1)
        self.assertEqual(results, [])
        executor.resolve_failure(skip=False)
        self.wait(lambda: len(failures) == 2)
        executor.resolve_failure(skip=True)
        self.wait(lambda: bool(done))
        self.assertEqual(failures, [0, 0])
        self.assertEqual(executor.skipped, 1)
        self.assertEqual(results, [(1, self.input)])

    def test_nonexistent_output_fails_without_advancing(self):
        self.method("missing", 'print("文件保存至：missing.xlsx")\n')
        executor = self.batch("missing", "unused")
        failures = []
        executor.task_failed.connect(lambda index, error: failures.append((index, error)))
        executor.start()
        self.wait(lambda: bool(failures))
        self.assertEqual(executor.current_index, 0)
        self.assertIn("missing.xlsx", failures[0][1])

    def test_retired_sorter_stays_unavailable_with_leftover_installation_files(self):
        retired = "Sorter-0.0.2"
        self.method(retired, 'Path("legacy-ran").touch()\n')
        self.method("Sorter-0.1.0", 'print("文件保存至：" + params["File"])\n')
        self.assertEqual(Datahelper.get_folders(self.work / "Methods"), ["Sorter-0.1.0"])

        executor = self.batch(retired, "Sorter-0.1.0")
        failures = []
        executor.task_failed.connect(lambda index, error: failures.append((index, error)))
        executor.start()
        self.wait(lambda: failures)
        self.assertEqual(failures[0][0], 0)
        self.assertIn("替换为 Sorter-0.1.0", failures[0][1])
        self.assertFalse((self.work / "legacy-ran").exists())

    def test_stop_reports_cancel_and_does_not_start_next_task(self):
        self.method("waiting", 'print("ready", flush=True)\ninput()\n')
        executor = self.batch("waiting", "unused")
        output, started, ended = [], [], []
        executor.output_ready.connect(output.append)
        executor.task_started.connect(lambda index, name: started.append(name))
        executor.task_failed.connect(lambda index, error: ended.append("failed"))
        executor.all_finished.connect(lambda: ended.append("finished"))
        executor.cancelled.connect(lambda: ended.append("cancelled"))
        executor.start()
        self.wait(lambda: "ready" in "".join(output))
        executor.stop()
        self.wait(lambda: bool(ended))
        self.assertEqual(ended, ["cancelled"])
        self.assertEqual(started, ["waiting"])

    def test_stop_releases_stdin_wait_before_terminating_browser_method(self):
        self.method("Cb_Spider--AromaNexus", """
try:
    print("ready", flush=True)
    input()
finally:
    Path("browser-closed").touch()
""")
        executor = self.batch("Cb_Spider--AromaNexus")
        output, cancelled = [], []
        executor.output_ready.connect(output.append)
        executor.cancelled.connect(lambda: cancelled.append(True))
        executor.start()
        self.wait(lambda: "ready" in "".join(output))
        executor.stop()
        self.wait(lambda: bool(cancelled))
        self.assertTrue((self.work / "browser-closed").is_file())

    def test_main_window_single_execution_uses_same_runner(self):
        self.method("Sorter-0.1.0", 'print("文件保存至：" + params["File"])\n')
        with patch.object(Datahelper, "load_settings", return_value={"auto_check_update": False}):
            window = Datahelper.MainForm()
        try:
            window.ChooseMethods.setCurrentIndex(window.ChooseMethods.findData("Sorter-0.1.0"))
            window.file.setText(str(self.input))
            window.run_clicked()
            self.assertFalse(window.batch.isEnabled())
            self.wait(lambda: window.job is None)
            self.assertIn("执行完成，输出文件", window.output_area.toPlainText())
            self.assertTrue(window.batch.isEnabled())
        finally:
            if window.job:
                window.job.stop()
                self.wait(lambda: window.job is None)
            window.close()

    def test_main_ri_dropdowns_keep_selections_and_submit_legacy_parameters(self):
        with patch.object(Datahelper, "load_settings", return_value={"auto_check_update": False}):
            window = Datahelper.MainForm()
        self.addCleanup(window.close)
        selector = window.ChooseMethods
        selector.setCurrentIndex(selector.findData("RI_Calculator"))
        window.file.setText(str(self.input))
        form = window.parameters
        self.assertEqual(form.values()[1], "L,A")
        form.inputs[0].setText(str(self.input))
        form.formula.setCurrentIndex(form.formula.findData("B"))
        form.aggregate.setCurrentIndex(form.aggregate.findData("MIN"))
        form.ri_name.setText("c")
        selector.setCurrentIndex(selector.findData("Threshold_Full"))
        self.assertTrue(form.formula.isHidden())
        self.assertEqual(form.values()[1], "d")
        selector.setCurrentIndex(selector.findData("RI_Calculator"))
        with patch.object(window, "start_single") as start:
            window.run_clicked()
        method, options = start.call_args.args
        self.assertEqual(method, "RI_Calculator")
        self.assertEqual(options["Para1"], str(self.input))
        self.assertEqual(options["Para2"], "B,MIN")
        self.assertEqual(options["Para3"], ",C")

    def test_batch_dialog_threshold_choices_keep_preset_codes(self):
        dialog = Datahelper.AddTaskDialog(["Threshold_Full", "RI_Calculator"])
        self.addCleanup(dialog.close)
        self.assertIsNone(dialog.get_task())
        dialog.method_combo.setCurrentIndex(dialog.method_combo.findData("Threshold_Full"))
        editor = dialog.parameters
        editor.inputs[0].setText("D")
        self.assertFalse(editor.threshold_mode.isEditable())
        for code in ("d", "c", "m"):
            editor.threshold_mode.setCurrentIndex(editor.threshold_mode.findData(code))
            self.assertEqual(dialog.get_task(), {"method": "Threshold_Full", "para1": "D", "para2": code, "para3": ""})
        dialog.method_combo.setCurrentIndex(dialog.method_combo.findData("RI_Calculator"))
        editor.formula.setCurrentIndex(editor.formula.findData("K"))
        editor.aggregate.setCurrentIndex(editor.aggregate.findData("MAX"))
        self.assertEqual(dialog.get_task()["para2"], "K,MAX")


class WorkbookTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()

    def run_method(self, method, filename, **options):
        control = self.work / "result.json"
        control.unlink(missing_ok=True)
        params = json.dumps({"File": str(filename), **options})
        run = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "Methods" / method / "__init__.py"), params],
            cwd=self.work, env={**os.environ, RESULT_PATH_ENV: str(control)},
            capture_output=True, encoding="utf-8", timeout=15,
        )
        path = json.loads(control.read_text(encoding="utf-8"))["output_file"] if control.exists() else None
        return run, path

    def run_terminal(self, command, source, *options):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(ROOT / "fp_datahelper_cli.py"), command,
             "--input", str(source), "--output-dir", str(self.work / "处理结果" / "Excel"), *options],
            cwd=self.work, capture_output=True, encoding="utf-8", timeout=15,
        )

    def test_terminal_chains_sort_and_offline_ri_with_cas(self):
        workbook = openpyxl.Workbook()
        workbook.active.append(["Time", "Name", "CAS", "Time", "Name", "Area"])
        workbook.active.append([2.9, "compound", "83-32-9", 3.1, "compound", 20])
        workbook.create_sheet("Notes")["A1"] = "original"
        source = self.work / "峰表.xlsx"
        workbook.save(source)
        original = source.read_bytes()

        reference = self.work / "参考标准.xlsx"
        standards = openpyxl.Workbook()
        standards.active.append([6, 2])
        standards.active.append([8, 4])
        standards.save(reference)

        sorted_run = self.run_terminal("sort", source, "--rt-tolerance", "0.5")
        self.assertEqual(sorted_run.returncode, 0, sorted_run.stderr)
        self.assertIn("Notes", sorted_run.stderr)
        sorted_path = Path(json.loads(sorted_run.stdout)["output_file"])
        ri_run = self.run_terminal("ri", sorted_path, "--alkanes", str(reference), "--cas-column", "C")
        self.assertEqual(ri_run.returncode, 0, ri_run.stderr)
        path = Path(json.loads(ri_run.stdout)["output_file"])
        self.assertEqual(path.parent, self.work / "处理结果" / "Excel")
        self.assertNotEqual(path, sorted_path)
        self.assertEqual(source.read_bytes(), original)
        result = openpyxl.load_workbook(path)
        try:
            headers, values = list(result.active.values)
            self.assertEqual(values[headers.index("保留指数(线性)")], 700)
            self.assertIn("83-32-9", values)
            self.assertEqual(result["Notes"]["A1"].value, "original")
        finally:
            result.close()

    def test_terminal_custom_threshold_filters_without_dialog(self):
        workbook = openpyxl.Workbook()
        workbook.active.append(["Name"])
        workbook.active.append(["ACETIC ACID"])
        source = self.work / "compounds.xlsx"
        workbook.save(source)
        run = self.run_terminal("threshold-full", source, "--match", "name",
                                "--selection", "min", "--type-filter", "recognition")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = openpyxl.load_workbook(json.loads(run.stdout)["output_file"])
        try:
            self.assertEqual(result.active["B2"].value, "60.0")
        finally:
            result.close()

    def test_terminal_fails_when_every_sheet_is_skipped(self):
        workbook = openpyxl.Workbook()
        workbook.active["A1"] = "No name column"
        source = self.work / "invalid.xlsx"
        workbook.save(source)
        run = self.run_terminal("threshold-simple", source)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "")
        self.assertIn("没有成功处理任何工作表", run.stderr)

    def test_manual_group_width_overrides_recognized_headers(self):
        sorter = load_method("Sorter-0.1.0")
        headers = ["Time", "Name", "Area", "Time", "Name", "Area"]
        self.assertEqual(sorter.detect_groups(headers)[1], 3)
        self.assertEqual(sorter.detect_groups(headers, 2)[1], 2)
        with self.assertRaises(ValueError):
            sorter.detect_groups(headers, 4)

    def test_sort_cli_manual_preserves_styles_and_reports_skipped_sheet(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["RT", "Peak", "Area", "RT", "Peak", "Area"])
        sheet.append([1, "A", 10, 1.5, "A", 20])
        sheet.append([5, "B", 30, 6, "B", 40])
        sheet["F2"].fill = PatternFill("solid", fgColor="FFC000")
        sheet.column_dimensions["F"].width = 24
        notes = workbook.create_sheet("Notes")
        notes["A1"] = "original"
        notes.merge_cells("A1:B1")
        source = self.work / "peaks.xlsx"
        workbook.save(source)

        run, output = self.run_method("Sorter-0.1.0", source, Para1="0.5", Para2="3")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Notes", run.stdout)
        self.assertIn("保留原表", run.stdout)
        result = openpyxl.load_workbook(output)
        try:
            self.assertEqual(list(result.active.values)[1:], [
                ("A", 1, 10, 1.5, 20),
                ("B", 5, 30, None, None),
                ("B", None, None, 6, 40),
            ])
            self.assertEqual(result.active["E2"].fill.fgColor.rgb[-6:], "FFC000")
            self.assertEqual(result.active.column_dimensions["E"].width, 24)
            self.assertIn("A1:B1", result["Notes"].merged_cells)
            self.assertEqual(result["Notes"]["A1"].value, "original")
        finally:
            result.close()

    def test_column_insertion_keeps_title_merge_styles_and_moved_merge(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.merge_cells("A1:D1")
        sheet["A1"] = "Title"
        sheet.append(["Name", "CAS", "Area", "Notes"])
        sheet.append(["compound", "83-32-9", 23, "a note"])
        sheet["C3"].font = Font(bold=True)
        sheet.merge_cells("D3:E3")
        sheet.column_dimensions["C"].width = 21

        self.assertFalse(should_append_columns(workbook))
        write_columns(sheet, 2, 3, ("Threshold",), [("0.08",)])
        self.assertEqual(sheet["C3"].value, "0.08")
        self.assertEqual(sheet["D3"].value, 23)
        self.assertTrue(sheet["D3"].font.bold)
        self.assertEqual(sheet.column_dimensions["D"].width, 21)
        self.assertIn("A1:D1", sheet.merged_cells)
        self.assertIn("E3:F3", sheet.merged_cells)

    def test_append_keeps_formula_references(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Name", "CAS", "Area"])
        sheet.append(["compound", "83-32-9", 23])
        workbook.create_sheet("Summary")["A1"] = "=Sheet!C2"
        append = should_append_columns(workbook)
        self.assertTrue(append)
        write_columns(sheet, 1, 3, ("Threshold",), [("0.08",)], append=append)
        self.assertEqual(sheet["C2"].value, 23)
        self.assertEqual(sheet["D2"].value, "0.08")
        self.assertEqual(workbook["Summary"]["A1"].value, "=Sheet!C2")

    def test_no_successful_sheets_exits_without_output(self):
        workbook = openpyxl.Workbook()
        workbook.active["A1"] = "Notes"
        source = self.work / "notes.xlsx"
        workbook.save(source)
        run, output = self.run_method("Si_Marker", source)
        self.assertNotEqual(run.returncode, 0)
        self.assertIsNone(output)
        self.assertIn("没有成功处理任何工作表", run.stdout)

    def test_sort_writes_one_tab_and_freezes_cross_sheet_formula_values(self):
        workbook = openpyxl.Workbook()
        raw = workbook.active
        raw.title = "Raw's peaks"
        other = workbook.create_sheet("Independent")
        for sheet in (raw, other):
            sheet.append(["Time", "Name", "Area", "Time", "Name", "Area"])
            sheet.append([2, "B", 20, 2.1, "B", 21])
            sheet.append([1, "A", 10, 1.1, "A", 11])
        summary = workbook.create_sheet("Summary")
        summary["A1"] = "='Raw''s peaks'!C2"
        workbook.create_sheet("Missing")["A1"] = '=INDIRECT("Independent!C2")'
        uncached = self.work / "uncached.xlsx"
        workbook.save(uncached)
        source = self.cache_formula_value(uncached, "sheet3", 20)
        original = source.read_bytes()
        result, output = self.run_method("Sorter-0.1.0", source, Para1="0.5")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("已保存的公式计算值", result.stdout)
        with contextlib.closing(openpyxl.load_workbook(output)) as sorted_book:
            self.assertEqual(sorted_book.sheetnames, workbook.sheetnames)
            self.assertEqual(sorted_book[raw.title]["A2"].value, "A")
            self.assertEqual(sorted_book[raw.title]["C2"].value, 10)
            self.assertEqual(sorted_book["Summary"]["A1"].value, 20)
            self.assertEqual(sorted_book["Missing"]["A1"].value, "#N/A")
            self.assertEqual(sorted_book["Missing"]["A1"].data_type, "e")
            self.assertEqual(sort_source_sheets(sorted_book), set())
        self.assertEqual(source.read_bytes(), original)

    def cache_formula_value(self, source, sheet_name, value):
        cached = self.work / f"{source.stem}-with-cache.xlsx"
        with zipfile.ZipFile(source) as previous, zipfile.ZipFile(cached, "w") as updated:
            for name in previous.namelist():
                content = previous.read(name)
                if name == f"xl/worksheets/{sheet_name}.xml":
                    self.assertIn(b"</f><v></v>", content)
                    content = content.replace(b"</f><v></v>", f"</f><v>{value}</v>".encode(), 1)
                updated.writestr(name, content)
        return cached

    def test_sort_copies_saved_formula_values_into_sorted_view(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Time", "Name", "Area", "Time", "Name", "Area"])
        sheet.append([2, "B", "=10+10", 2.1, "B", 21])
        sheet.append([1, "A", 10, 1.1, "A", 11])
        source = self.work / "with-formula.xlsx"
        workbook.save(source)
        missing, output = self.run_method("Sorter-0.1.0", source, Para1="0.5")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("C2 没有已保存的计算结果", missing.stdout)
        self.assertIsNone(output)

        cached = self.cache_formula_value(source, "sheet1", 20)
        original = cached.read_bytes()
        result, output = self.run_method("Sorter-0.1.0", cached, Para1="0.5")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with contextlib.closing(openpyxl.load_workbook(output)) as sorted_book:
            self.assertEqual(sorted_book.sheetnames, ["Sheet"])
            self.assertEqual(sorted_book.active["A3"].value, "B")
            self.assertEqual(sorted_book.active["C3"].value, 20)
            self.assertEqual(sorted_book.active["C3"].data_type, "n")
        self.assertEqual(cached.read_bytes(), original)

    def test_sort_drops_archived_tab_from_previous_candidate(self):
        from openpyxl.workbook.defined_name import DefinedName

        workbook = openpyxl.Workbook()
        workbook.active.title = "Raw"
        workbook.active["A1"] = "Archived source"
        sheet = workbook.create_sheet("Raw_排序")
        sheet.append(["Time", "Name", "Area", "Time", "Name", "Area"])
        sheet.append([2, "B", 20, 2.1, "B", 21])
        sheet.append([1, "A", 10, 1.1, "A", 11])
        workbook.active = sheet
        workbook.defined_names.add(DefinedName(SORT_SOURCE_NAME, attr_text="'Raw'!$A$1", hidden=True))
        source = self.work / "pre-release.xlsx"
        workbook.save(source)
        result, output = self.run_method("Sorter-0.1.0", source, Para1="0.5")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with contextlib.closing(openpyxl.load_workbook(output)) as sorted_book:
            self.assertEqual(sorted_book.sheetnames, ["Raw_排序"])
            self.assertEqual(sorted_book.active["A2"].value, "A")
            self.assertEqual(sort_source_sheets(sorted_book), set())

    def test_ri_interpolates_reference_with_gap_for_both_formulas(self):
        reference = self.work / "alkanes.xlsx"
        source = self.work / "peaks.xlsx"
        workbook = openpyxl.Workbook()
        workbook.active.append(["C", "Time"])
        workbook.active.append([6, 2])
        workbook.active.append([8, 4])
        workbook.save(reference)
        peaks = openpyxl.Workbook()
        peaks.active.append(["Name", "Time", "Time 2"])
        peaks.active.append(["linear midpoint", 3])
        peaks.active.append(["log midpoint", math.sqrt(8)])
        peaks.active.append(["upper", 4])
        peaks.active.append(["valid with NaN", 3, "NaN"])
        peaks.active.append(["valid with infinity", "inf", 3])
        peaks.active.append(["no valid time", "NaN", "-inf"])
        peaks.save(source)
        result, output = self.run_method(
            "RI_Calculator", source, Para1=str(reference), Para2="B,A"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with contextlib.closing(openpyxl.load_workbook(output)) as report:
            self.assertEqual([row[1:3] for row in list(report.active.values)[1:]],
                             [(717, 700), (700, 682.8), (800, 800),
                              (717, 700), (717, 700), (None, None)])

    def test_ri_rejects_duplicate_carbon_or_nonincreasing_time(self):
        method = load_method("RI_Calculator")
        for second, message in (([6, 4], "重复"), ([7, 2], "递增"), ([7, None], "有效的保留时间")):
            with self.subTest(second=second):
                workbook = openpyxl.Workbook()
                workbook.active.append([6, 2])
                workbook.active.append(second)
                path = self.work / "invalid-reference.xlsx"
                workbook.save(path)
                with self.assertRaisesRegex(ValueError, message):
                    method.load_alkanes(path)

    def test_cas_header_after_preamble_with_automatic_or_manual_column(self):
        shutil.copytree(ROOT / "Database", self.work / "Database")
        workbook = openpyxl.Workbook()
        workbook.active.append(["样品批次"])
        workbook.active.append(["CAS"])
        workbook.active.append(["83-32-9"])
        source = self.work / "preamble.xlsx"
        workbook.save(source)
        for param in ("", "A"):
            with self.subTest(param=param):
                result, output = self.run_method("CAS_to_Threshold", source, Para1=param)
                self.assertEqual(result.returncode, 0, result.stdout)
                with contextlib.closing(openpyxl.load_workbook(output)) as enriched:
                    self.assertEqual(list(enriched.active.values), [
                        ("样品批次", None), ("CAS", "嗅觉阈值"), ("83-32-9", "0.08"),
                    ])

    def test_cas_header_in_first_row_returns_original_simple_value(self):
        shutil.copytree(ROOT / "Database", self.work / "Database")
        workbook = openpyxl.Workbook()
        workbook.active.append(["CAS No."])
        workbook.active.append(["64-19-7"])
        source = self.work / "first-row.xlsx"
        workbook.save(source)
        result, output = self.run_method("CAS_to_Threshold", source)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with contextlib.closing(openpyxl.load_workbook(output)) as enriched:
            self.assertEqual(list(enriched.active.values), [("CAS No.", "嗅觉阈值"), ("64-19-7", "180")])

    def test_threshold_default_can_lookup_name_without_cas(self):
        shutil.copytree(ROOT / "Database", self.work / "Database")
        workbook = openpyxl.Workbook()
        workbook.active.append(["Sample information"])
        workbook.active.append(["Name"])
        workbook.active.append(["ACENAPHTHENE"])
        source = self.work / "names.xlsx"
        workbook.save(source)
        result, output = self.run_method("Threshold_Full", source)
        self.assertEqual(result.returncode, 0, result.stdout)
        with contextlib.closing(openpyxl.load_workbook(output)) as enriched:
            self.assertEqual(enriched.active["B3"].value, "0.08")

    def test_recognition_minimum_excludes_unclassified_records(self):
        method = load_method("Threshold_Full")
        _, cas, names = method.load_full_thresholds(ROOT / "Database/Threshold_full.json")
        workbook = openpyxl.Workbook()
        workbook.active.append(["Name"])
        workbook.active.append(["ACETIC ACID"])
        columns, stats = method.process_custom_mode(
            workbook.active, "", cas, names,
            {"match_mode": "name", "value_mode": "min", "type_filter": "recognition"},
        )
        self.assertEqual(columns[-1], [("60.0",)])
        self.assertEqual(stats["matched"], 1)

    def test_manual_cancel_aborts_workbook_and_leaves_no_output(self):
        from PyQt5.QtWidgets import QDialog

        app = QApplication.instance() or QApplication([])
        method = load_method("Threshold_Full")
        shutil.copytree(ROOT / "Database", self.work / "Database")
        workbook = openpyxl.Workbook()
        second = workbook.create_sheet("Other")
        for sheet in (workbook.active, second):
            sheet.append(["CAS"])
            sheet.append(["83-32-9"])
        source = self.work / "cancel.xlsx"
        workbook.save(source)
        parameters = json.dumps({"File": str(source), "Para2": "m"})
        cwd = Path.cwd()
        try:
            os.chdir(self.work)
            with (
                patch.object(sys, "argv", ["method", parameters]),
                patch.object(method, "ManualModeSettingsWindow") as settings,
                patch.object(method, "ManualModeDialog") as selection,
                patch.dict(os.environ, {RESULT_PATH_ENV: str(self.work / "result.json")}),
            ):
                settings.return_value.exec_.return_value = QDialog.Accepted
                settings.return_value.get_settings.return_value = {"use_cas": True, "use_name": False}
                selection.return_value.exec_.return_value = QDialog.Rejected
                self.assertEqual(run_script(method.main), METHOD_CANCELLED_EXIT_CODE)
                self.assertEqual(selection.call_count, 1)
        finally:
            os.chdir(cwd)
        self.assertFalse((self.work / "result.json").exists())
        self.assertFalse((self.work / "output").exists())

    def test_simple_and_full_thresholds_use_their_own_records(self):
        method = load_method("Threshold_Full")
        _, cas, _ = method.load_full_thresholds(ROOT / "Database/Threshold_full.json")
        simple = json.loads((ROOT / "Database/Threshold.json").read_text(encoding="utf-8"))
        self.assertEqual(simple["64-19-7"], "180")
        self.assertEqual(method.get_latest_threshold(cas["64-19-7"]["thresholds"])["value"], "99")

    def test_chemicalbook_names_unavailable_web_response(self):
        from unittest.mock import Mock

        method = load_method("Cb_Spider--AromaNexus")
        driver = Mock()
        driver.execute_script.return_value = 503
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            method.check_page_status(driver)
        driver.execute_script.return_value = 200
        method.check_page_status(driver)

    def test_chemicalbook_explains_failure_without_interactive_input(self):
        method = load_method("Cb_Spider--AromaNexus")
        with (open(os.devnull, "w", encoding="utf-8") as log,
              patch.object(method, "_get_data_logic", side_effect=RuntimeError("HTTP 503")),
              patch("builtins.input", side_effect=EOFError),
              contextlib.redirect_stdout(log)):
            with self.assertRaisesRegex(OSError, "需人工处理：HTTP 503"):
                method.get_chemicalbook_data_with_retry(None, "64-19-7")

    def test_example_sort_and_ri(self):
        result, sorted_file = self.run_method("Sorter-0.1.0", ROOT / "example.xlsx", Para1="0.5")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        result, ri_file = self.run_method(
            "RI_Calculator", sorted_file, Para1=str(ROOT / "exampleRI.xlsx"), Para2="B,A"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        workbook = openpyxl.load_workbook(ri_file)
        try:
            self.assertEqual(workbook.sheetnames, ["BT-A", "BT-C", "BT-D", "BT-B"])
            for sheet in workbook:
                header = next(sheet.values)
                self.assertIn("保留指数(Kovats)", header)
                self.assertIn("保留指数(线性)", header)
        finally:
            workbook.close()

    def test_threshold_methods_and_silicon_preserve_sheets_and_styles(self):
        shutil.copytree(ROOT / "Database", self.work / "Database")
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Name", "CAS", "Time"])
        sheet.append(["ACENAPHTHENE", "83-32-9", 2])
        sheet.append(["trimethylsilyl compound", None, 3])
        sheet["A3"].font = Font(bold=True, italic=True)
        workbook.create_sheet("Notes")["A1"] = "original"
        source = self.work / "compounds.xlsx"
        workbook.save(source)

        for method, header in (
            ("CAS_to_Threshold", "嗅觉阈值"),
            ("Threshold_Full", "嗅觉阈值(mg/L)"),
        ):
            with self.subTest(method=method):
                run, enriched = self.run_method(method, source)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                self.assertIn("Notes", run.stdout)
                run, marked = self.run_method("Si_Marker", enriched)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                result = openpyxl.load_workbook(marked)
                try:
                    self.assertEqual(result["Notes"]["A1"].value, "original")
                    self.assertEqual(result.active["C1"].value, header)
                    self.assertEqual(result.active["C2"].value, "0.08")
                    font = result.active["A3"].font
                    self.assertTrue(font.bold and font.italic)
                    self.assertEqual(font.color.rgb[-6:], "FF0000")
                finally:
                    result.close()

    def test_ri_reports_nist_output_after_intermediate_workbook(self):
        app = QApplication.instance() or QApplication([])
        module = load_method("RI_Calculator")
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Name", "CAS", "Time"])
        sheet.append(["compound", "83-32-9", 3])
        source = self.work / "compounds.xlsx"
        workbook.save(source)
        reference = self.work / "reference.xlsx"
        workbook = openpyxl.Workbook()
        workbook.active.append([6, 2])
        workbook.active.append([7, 4])
        workbook.save(reference)
        control = self.work / "result.json"
        parameters = json.dumps({"File": str(source), "Para1": str(reference)})

        cwd = Path.cwd()
        try:
            os.chdir(self.work)
            with (patch.object(sys, "argv", ["method", parameters]),
                  patch.dict(os.environ, {RESULT_PATH_ENV: str(control)}),
                  patch.object(module.QMessageBox, "question", return_value=module.QMessageBox.Yes),
                  patch.object(module, "get_nist_ri", return_value=651) as lookup,
                  patch.object(module.time, "sleep")):
                module.main()
                lookup.assert_called_once_with("83-32-9", 650)
        finally:
            os.chdir(cwd)
        final = Path(json.loads(control.read_text(encoding="utf-8"))["output_file"])
        self.assertTrue(final.name.endswith("_with_RI_NIST.xlsx"))
        self.assertEqual(len(list(final.parent.glob("*_with_RI.xlsx"))), 1)
        result = openpyxl.load_workbook(final)
        try:
            self.assertEqual(list(result.active.values)[1], ("compound", 650, 651, "83-32-9", 3))
        finally:
            result.close()

    def test_chemicalbook_retries_then_writes_new_column(self):
        module = load_method("Cb_Spider--AromaNexus")
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Name", "CAS", "Time"])
        sheet.append(["compound", "83-32-9", 3])
        found = {"CB_Odor_Desc": "floral", "CB_Odor_Threshold": "\\", "CB_Odor_Type": "\\"}
        with (patch("builtins.input", return_value="") as confirm,
              patch.object(module, "_get_data_logic", side_effect=[RuntimeError("try again"), found]),
              patch.object(module.time, "sleep")):
            columns = module.process_sheet_add_odor(sheet, "", object(), show_progress=False)
        confirm.assert_called_once()
        write_columns(sheet, *columns)
        self.assertEqual(sheet["C2"].value, "气味:floral")

    def test_cas_lookup_preserves_name_style_when_adding_a_column(self):
        module = load_method("Name_to_CAS--AromaNexus")
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Name", "Time"])
        sheet.append(["compound", 2])
        sheet["A2"].font = Font(bold=True)
        with (patch.object(module, "get_cas_by_name", return_value="83-32-9") as lookup,
              patch.object(module.time, "sleep")):
            columns = module.process_sheet_add_cas(sheet, "", show_progress=False)
        lookup.assert_called_once_with("compound")
        write_columns(sheet, *columns)
        self.assertEqual(list(sheet.values)[1], ("83-32-9", "compound", 2))
        self.assertTrue(sheet["B2"].font.bold)

    def test_alignment_preview_and_audit_agree_on_header_groups_and_skips(self):
        book = openpyxl.Workbook()
        book.active.title = "Peaks"
        book.active.append(["Chromatogram export"])
        book.active.append(["Time", "Name", "Area", "Time", "Name", "Area"])
        book.active.append([1, "benzene", 8, 1.1, "benzene", 7])
        book.active.append([1.2, "benzene", 12, 1.3, "benzene", 10])
        book.active.append([4, None, 9])
        bad = book.create_sheet("Merged")
        bad.append(["Time", "Name", "Area", "Time", "Name", "Area"])
        bad.append([1, "benzene", 8, 1.1, "benzene", 7])
        bad.merge_cells("B2:C2")
        filename = self.work / "alignment.xlsx"
        book.save(filename)
        original = filename.read_bytes()

        preview = self.run_terminal("sort", filename, "--preview")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        preview_book = openpyxl.load_workbook(json.loads(preview.stdout)["output_file"])
        try:
            _, group_one, group_two, *skips = preview_book.active.values
            self.assertEqual(group_one[:7], ("Peaks", 2, 1, "A", "Time", "B", "Name"))
            self.assertEqual(group_two[:7], ("Peaks", 2, 2, "D", "Time", "E", "Name"))
            self.assertTrue(all(row[0] == "Merged" and "合并单元格" in row[-1] for row in skips))
        finally:
            preview_book.close()

        aligned = self.run_terminal("sort", filename, "--rt-tolerance", "0.5", "--audit")
        self.assertEqual(aligned.returncode, 0, aligned.stderr)
        result = openpyxl.load_workbook(json.loads(aligned.stdout)["output_file"])
        try:
            review = list(result["对齐复核"].values)[1:]
            matched = next(row for row in review if row[:5] == ("Peaks", "采用", 3, 2, 3))
            self.assertAlmostEqual(matched[7], 0.1)
            self.assertTrue(any(row[:5] == ("Peaks", "候选冲突", 3, 1, 4) for row in review))
            self.assertTrue(any(row[1] == "跳过峰" and row[4] == 5 for row in review))
            self.assertTrue(any(row[:2] == ("Merged", "跳过工作表") for row in review))
            self.assertEqual(result.sheetnames, ["Peaks", "Merged", "对齐复核"])
        finally:
            result.close()
        self.assertEqual(filename.read_bytes(), original)

    def test_alignment_includes_exact_tolerance_and_skips_blank_names(self):
        book = openpyxl.Workbook()
        book.active.append(["Time", "Name", "Area", "Time", "Name", "Area"])
        book.active.append([0.6, "boundary", 1, 1.1, "boundary", 2])
        book.active.append([0.6, "beyond", 3, 1.1000001, "beyond", 4])
        book.active.append([1.0, "   ", 5, 1.1, "\t", 6])
        source = self.work / "alignment-boundary.xlsx"
        book.save(source)

        aligned = self.run_terminal("sort", source, "--rt-tolerance", "0.5", "--audit")
        self.assertEqual(aligned.returncode, 0, aligned.stderr)
        with contextlib.closing(openpyxl.load_workbook(json.loads(aligned.stdout)["output_file"])) as result:
            self.assertEqual(list(result.active.values)[1:], [
                ("boundary", 0.6, 1, 1.1, 2),
                ("beyond", 0.6, 3, None, None),
                ("beyond", None, None, 1.1000001, 4),
            ])
            audit = list(result["对齐复核"].values)[1:]
            self.assertEqual([row[7] for row in audit if row[5] == "boundary"], [0, 0.5])
            blank = [row for row in audit if row[4] == 4]
            self.assertEqual([(row[1], row[3]) for row in blank], [("跳过峰", 1), ("跳过峰", 2)])

    def test_network_cache_resumes_only_unconfirmed_lookups_after_reopen(self):
        import sqlite3
        from Methods.lookup_cache import open_lookup_cache

        module = load_method("Name_to_CAS--AromaNexus")
        sheet = openpyxl.Workbook().active
        sheet.append(["Name"])
        sheet.append(["acetic acid"])
        sheet.append(["benzene"])
        path = self.work / "lookup.sqlite3"
        with patch.object(module.time, "sleep"):
            with (open_lookup_cache(path) as cache,
                  patch.object(module, "get_cas_by_name", side_effect=["64-19-7", "Connection Error"])):
                columns = module.process_sheet_add_cas(sheet, "", show_progress=False, cache=cache)
                self.assertEqual(columns[-1], [("64-19-7",), ("Connection Error",)])
            with contextlib.closing(sqlite3.connect(path)) as database:
                records = list(database.execute("SELECT status, source_url, checked_at FROM lookups ORDER BY lookup_key"))
                self.assertEqual([row[0] for row in records], ["confirmed", "retry"])
                self.assertIn("Name=acetic+acid", records[0][1])
                self.assertTrue(records[0][2].endswith("+00:00"))
            with (open_lookup_cache(path) as cache,
                  patch.object(module, "get_cas_by_name", return_value="71-43-2") as lookup):
                columns = module.process_sheet_add_cas(sheet, "", show_progress=False, cache=cache)
                self.assertEqual(columns[-1], [("64-19-7",), ("71-43-2",)])
                lookup.assert_called_once_with("benzene")

    def test_odor_http_error_remains_retryable_and_cache_hits_skip_chrome(self):
        from unittest.mock import Mock
        from Methods.lookup_cache import open_lookup_cache
        from method_support import OUTPUT_DIR_ENV

        module = load_method("Cb_Spider--AromaNexus")
        book = openpyxl.Workbook()
        book.active.append(["CAS"])
        book.active.append(["83-32-9"])
        source = self.work / "odor.xlsx"
        book.save(source)
        cache_path = self.work / "odor-cache.sqlite3"
        result = {"CB_Odor_Desc": "floral", "CB_Odor_Threshold": "\\", "CB_Odor_Type": "\\"}
        driver = Mock()
        with (patch.object(module, "open_lookup_cache", side_effect=lambda: open_lookup_cache(cache_path)),
              patch.dict(os.environ, {OUTPUT_DIR_ENV: str(self.work / "odor-output")}),
              patch.object(sys, "argv", ["odor", json.dumps({"File": str(source)})]),
              patch.object(module.time, "sleep"), patch("builtins.input", side_effect=EOFError),
              patch.object(module, "init_driver", return_value=driver) as launch,
              patch.object(module, "_get_data_logic", side_effect=[RuntimeError("HTTP 503"), result]) as lookup):
            with self.assertRaisesRegex(OSError, "HTTP 503"):
                module.main()
            module.main()
            module.main()
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(lookup.call_count, 2)
        self.assertEqual(driver.quit.call_count, 2)
        files = list((self.work / "odor-output").glob("*.xlsx"))
        self.assertEqual(len(files), 2)
        for filename in files:
            workbook = openpyxl.load_workbook(filename)
            try:
                self.assertEqual(workbook.active["B2"].value, "气味:floral")
            finally:
                workbook.close()

    def test_selected_threshold_provenance_and_unit_normalized_oav_ranks(self):
        book = openpyxl.Workbook()
        book.active.append(["CAS", "样品 A 浓度", "样品 B 浓度"])
        book.active.append(["64-19-7", 198000, 9.9])
        book.active.append(["83-32-9", 800, 0.8])
        book.active.append(["83-32-9", 800, -1])
        book.active.append(["unknown", 1, 2])
        peaks = self.work / "quantified.xlsx"
        book.save(peaks)
        calculated = self.run_terminal("threshold-full", peaks, "--trace", "--oav-medium", "water",
                                       "--concentration", "B=ug/L", "--concentration", "C=mg/L")
        self.assertEqual(calculated.returncode, 0, calculated.stderr)
        result = openpyxl.load_workbook(json.loads(calculated.stdout)["output_file"])
        try:
            acetic = list(result["阈值溯源"].values)[1]
            self.assertEqual(acetic[2], "64-19-7")
            self.assertEqual(acetic[5:12], ("99", "99", "mg/L", "Czerny et al.", 2008, "detection", "水"))
            cases = list(result["OAV排名"].values)[1:]
            self.assertEqual([(row[3], row[4]) for row in cases[:4]], [(1, 10), (1, 10), (3, 2), (None, None)])
            self.assertAlmostEqual(cases[5][4], 0.1)
            self.assertEqual(cases[6][-1], "缺少有效的定量浓度")
            original = openpyxl.load_workbook(peaks)
            try:
                self.assertEqual(original.active["B2"].value, 198000)
            finally:
                original.close()
        finally:
            result.close()

    def test_oav_ranks_equal_ratios_with_understated_worksheet_dimensions(self):
        book = openpyxl.Workbook()
        book.active.append(["CAS", "Concentration"])
        book.active.append(["83-32-9", 0.00072])
        book.active.append(["64-19-7", 0.891])
        book.active.append(["83-32-9", 0.00008])
        normal = self.work / "normal.xlsx"
        book.save(normal)
        peaks = self.work / "understated.xlsx"
        with zipfile.ZipFile(normal) as original, zipfile.ZipFile(peaks, "w") as updated:
            for name in original.namelist():
                data = original.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    self.assertIn(b'<dimension ref="A1:B4"/>', data)
                    data = data.replace(b'<dimension ref="A1:B4"/>', b'<dimension ref="A1:A1"/>')
                updated.writestr(name, data)

        calculated = self.run_terminal("threshold-full", peaks, "--oav-medium", "water", "--concentration", "B=mg/L")
        self.assertEqual(calculated.returncode, 0, calculated.stderr)
        with contextlib.closing(openpyxl.load_workbook(json.loads(calculated.stdout)["output_file"])) as result:
            ranks = list(result["OAV排名"].values)[1:]
            self.assertEqual([(row[3], row[4], row[5]) for row in ranks],
                             [(1, 0.009, 2), (1, 0.009, 3), (3, 0.001, 4)])

    def test_oav_rejects_retention_time_as_concentration(self):
        book = openpyxl.Workbook()
        book.active.append(["CAS", "Retention time (min)"])
        book.active.append(["83-32-9", 3.7])
        peaks = self.work / "retention.xlsx"
        book.save(peaks)

        calculated = self.run_terminal("threshold-full", peaks, "--oav-medium", "water", "--concentration", "B=mg/L")
        self.assertNotEqual(calculated.returncode, 0)
        self.assertIn("列 B 不是定量浓度列", calculated.stderr)
        self.assertFalse(calculated.stdout.strip())


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        self.program = self.work / "installed"
        self.program.mkdir()
        self.updater = Updater("test/repo", "0.3.0")
        self.updater.program_dir = self.program
        (self.program / "Datahelper.py").write_text("old main", encoding="utf-8")
        (self.program / "updater.py").write_text("old updater", encoding="utf-8")

    def archive(self, members, *, prefix=""):
        path = self.work / "release.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name, value in members.items():
                archive.writestr(prefix + name, value)
        return path

    def test_updates_code_without_replacing_user_files(self):
        preserved = (
            "user_data/settings.json", "config/settings.json", "config/user_workflows.json",
            "output/example.xlsx", "Methods/local_method/__init__.py",
        )
        for name in preserved:
            path = self.program / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("keep", encoding="utf-8")
        archive = self.archive({
            "Datahelper.py": "new main", "updater.py": "new updater", "method_process.py": "new worker",
            "fp_datahelper_cli.py": "new terminal", "skill_updates.py": "new checks",
            "scripts/install_skill.py": "new installer", "scripts/install_skill.ps1": "new bootstrap",
            "skills/fp-datahelper/SKILL.md": "new skill",
            "builtin_workflows.json": '{"packaged": []}',
            "config/builtin_workflows.json": '{"new": []}', "启动.bat": "new launcher",
            **{name: "packaged version" for name in preserved if not name.startswith("Methods/")},
        }, prefix="FP-DataHelper/")
        self.updater.apply_update(archive)
        for name in preserved:
            self.assertEqual((self.program / name).read_text(encoding="utf-8"), "keep")
        self.assertEqual((self.program / "Datahelper.py").read_text(encoding="utf-8"), "new main")
        self.assertTrue((self.program / "method_process.py").is_file())
        self.assertTrue((self.program / "builtin_workflows.json").is_file())
        self.assertTrue((self.program / "启动.bat").is_file())
        self.assertEqual((self.program / "scripts" / "install_skill.ps1").read_text(encoding="utf-8"), "new bootstrap")
        self.assertEqual((self.program / "skills" / "fp-datahelper" / "SKILL.md").read_text(encoding="utf-8"), "new skill")

    def test_failed_replace_restores_previous_program_files(self):
        archive = self.archive({
            "Datahelper.py": "new main", "updater.py": "new updater",
            "Methods/New/__init__.py": "new method",
        })
        replace = os.replace

        def fail_last(src, dst):
            if Path(src).parent.name == "staged" and Path(dst).name == "Datahelper.py":
                raise PermissionError("simulated write failure")
            return replace(src, dst)

        with patch("updater.os.replace", side_effect=fail_last):
            with self.assertRaises(PermissionError):
                self.updater.apply_update(archive)
        self.assertEqual((self.program / "Datahelper.py").read_text(encoding="utf-8"), "old main")
        self.assertEqual((self.program / "updater.py").read_text(encoding="utf-8"), "old updater")
        self.assertFalse((self.program / "Methods").exists())

    def test_invalid_package_cannot_modify_program(self):
        archive = self.archive({"Datahelper.py": "new main"})
        with self.assertRaises(ValueError):
            self.updater.apply_update(archive)
        self.assertEqual((self.program / "Datahelper.py").read_text(encoding="utf-8"), "old main")


class UserConfigurationTests(unittest.TestCase):
    def test_built_in_presets_prefer_release_resource_and_support_legacy_layout(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            config = root / "config"
            config.mkdir()
            packaged = root / "builtin_workflows.json"
            (config / packaged.name).write_text('{"old": []}', encoding="utf-8")
            with patch.multiple(Datahelper, CONFIG_DIR=config, BUILTIN_WORKFLOWS_FILE=packaged):
                self.assertEqual(Datahelper.load_builtin_workflows(), {"old": []})
                packaged.write_text('{"new": []}', encoding="utf-8")
                self.assertEqual(Datahelper.load_builtin_workflows(), {"new": []})

    def test_legacy_files_are_read_and_changes_go_to_user_directory(self):
        with tempfile.TemporaryDirectory() as name:
            config = Path(name) / "config"
            config.mkdir()
            local = Path(name) / "user_data"
            old_settings = config / "settings.json"
            old_settings.write_text('{"auto_check_update": false}', encoding="utf-8")
            (config / "user_workflows.json").write_text('{"old": []}', encoding="utf-8")
            with patch.multiple(Datahelper, CONFIG_DIR=config, USER_DATA_DIR=local,
                                SETTINGS_FILE=local / "settings.json",
                                USER_WORKFLOWS_FILE=local / "user_workflows.json",
                                BUILTIN_WORKFLOWS_FILE=config / "builtin_workflows.json"):
                self.assertFalse(Datahelper.load_settings()["auto_check_update"])
                self.assertEqual(Datahelper.load_workflows(), {"old": []})
                Datahelper.save_settings({"auto_check_update": True})
                Datahelper.save_user_config(Datahelper.USER_WORKFLOWS_FILE, {})
                self.assertTrue(Datahelper.load_settings()["auto_check_update"])
                self.assertEqual(Datahelper.load_workflows(), {})
                self.assertEqual(old_settings.read_text(encoding="utf-8"), '{"auto_check_update": false}')
