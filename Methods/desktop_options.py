"""Shared desktop editors for method parameters and result options."""

import json
import re

from PyQt5 import QtCore, QtWidgets as Qt


COLUMN_PATTERN = re.compile(r"[A-Z]{1,3}")
METHOD_PRESENTATION = {
    "Sorter-0.1.0": ("对齐样品峰表", ("时间容差（分钟）", "每组列数")),
    "RI_Calculator": ("计算保留指数", ("烷烃参考表",)),
    "CAS_to_Threshold": ("查最小嗅觉阈值", ("CAS 列",)),
    "Threshold_Full": ("查完整版嗅觉阈值", ("CAS 列",)),
    "Si_Marker": ("标记含硅化合物", ("名称列",)),
    "Name_to_CAS--AromaNexus": ("查询 CAS 号", ("名称列",)),
    "Cb_Spider--AromaNexus": ("查询香气属性", ("CAS 列",)),
}


class MethodParameterForm(Qt.QWidget):
    def __init__(self, methods_dir, parent=None):
        super().__init__(parent)
        self.methods_dir = methods_dir
        self.method = None
        self.form = Qt.QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setFieldGrowthPolicy(Qt.QFormLayout.AllNonFixedFieldsGrow)
        self.form.setVerticalSpacing(10)
        self.labels = {}

        self.inputs = [Qt.QLineEdit() for _ in range(3)]
        self.reference_button = Qt.QPushButton("选择…")
        self.reference_button.clicked.connect(self.choose_reference)
        reference = Qt.QWidget()
        reference_layout = Qt.QHBoxLayout(reference)
        reference_layout.setContentsMargins(0, 0, 0, 0)
        reference_layout.addWidget(self.inputs[0], stretch=1)
        reference_layout.addWidget(self.reference_button)
        self.text_rows = [reference, *self.inputs[1:]]
        for row, editor in zip(self.text_rows, self.inputs):
            self.add_field("", row, buddy=editor)

        self.formula = self.add_choice("RI 公式", [("线性插值", "L"), ("Kovats 对数插值", "K"), ("两种公式", "B")])
        self.aggregate = self.add_choice("保留时间取值", [("平均值", "A"), ("最小值", "MIN"), ("最大值", "MAX")])
        self.threshold_mode = self.add_choice("查询模式", [("默认（最新阈值）", "d"),
                                                       ("自定义筛选", "c"), ("逐行手动选择", "m")])
        self.ri_cas = Qt.QLineEdit()
        self.ri_name = Qt.QLineEdit()
        self.ri_columns = Qt.QWidget()
        columns = Qt.QHBoxLayout(self.ri_columns)
        columns.setContentsMargins(0, 0, 0, 0)
        for label, editor in (("CAS 列", self.ri_cas), ("名称列", self.ri_name)):
            editor.setAccessibleName(label)
            editor.setPlaceholderText(label)
            editor.setToolTip("留空自动识别，也可以填写 Excel 列字母。")
            columns.addWidget(editor)
        self.add_field("列映射", self.ri_columns, buddy=self.ri_cas)
        self.set_method(None)

    def add_field(self, title, widget, *, buddy):
        widget.setParent(self)
        label = Qt.QLabel(title, self)
        label.setBuddy(buddy)
        self.labels[widget] = label

    def add_choice(self, label, items):
        combo = Qt.QComboBox()
        for title, value in items:
            combo.addItem(title, value)
        self.add_field(label, combo, buddy=combo)
        return combo

    def set_method(self, method, saved=("", "", "")):
        self.method = method
        config = {}
        if method:
            try:
                config = json.loads((self.methods_dir / method / "Config.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        labels = METHOD_PRESENTATION.get(method, ("", ("参数 1", "参数 2", "参数 3")))[1]
        visible = []
        for index, (row, editor, value) in enumerate(zip(self.text_rows, self.inputs, saved), 1):
            hint = config.get(f"Para{index}", "")
            if method and index <= len(labels) and hint != "无":
                self.labels[row].setText(labels[index - 1])
                visible.append(row)
            editor.setPlaceholderText(hint)
            editor.setText(value)
        self.reference_button.setVisible(method == "RI_Calculator")
        if method == "RI_Calculator":
            formula, _, aggregate = saved[1].upper().partition(",")
            self.formula.setCurrentIndex(max(0, self.formula.findData(formula.strip())))
            self.aggregate.setCurrentIndex(max(0, self.aggregate.findData(aggregate.strip())))
            cas, _, name = saved[2].partition(",")
            self.ri_cas.setText(cas.strip())
            self.ri_name.setText(name.strip())
            visible.extend((self.formula, self.aggregate, self.ri_columns))
        elif method == "Threshold_Full":
            mode = saved[1].strip().lower()
            mode = {"default": "d", "custom": "c", "manual": "m"}.get(mode, mode)
            self.threshold_mode.setCurrentIndex(max(0, self.threshold_mode.findData(mode)))
            visible.append(self.threshold_mode)

        while self.form.rowCount():
            self.form.takeRow(0)
        for widget, label in self.labels.items():
            widget.setVisible(widget in visible)
            label.setVisible(widget in visible)
        for widget in visible:
            self.form.addRow(self.labels[widget], widget)

    def choose_reference(self):
        filename, _ = Qt.QFileDialog.getOpenFileName(self, "选择烷烃参考表", self.inputs[0].text(),
                                                    "Excel 工作簿 (*.xlsx)")
        if filename:
            self.inputs[0].setText(filename)

    def values(self):
        first, second, third = (editor.text() for editor in self.inputs)
        if self.method == "RI_Calculator":
            second = f"{self.formula.currentData()},{self.aggregate.currentData()}"
            cas, name = (editor.text().strip().upper() for editor in (self.ri_cas, self.ri_name))
            third = f"{cas},{name}" if cas or name else ""
        elif self.method == "Threshold_Full":
            second = self.threshold_mode.currentData()
        return first, second, third


class OavColumnsDialog(Qt.QDialog):
    def __init__(self, mapping, parent=None):
        super().__init__(parent)
        self.mapping = dict(mapping)
        self.setWindowTitle("OAV 排名")
        self.resize(530, 355)
        layout = Qt.QVBoxLayout(self)
        description = Qt.QLabel("为每个样品指定定量浓度列及单位。每列单独排名。")
        description.setWordWrap(True)
        layout.addWidget(description)
        self.water = Qt.QCheckBox("确认水中阈值适用于这些样品的定量浓度")
        self.water.setChecked(bool(mapping))
        layout.addWidget(self.water)

        self.table = Qt.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["浓度列", "单位"])
        self.table.horizontalHeader().setSectionResizeMode(0, Qt.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, Qt.QHeaderView.Stretch)
        self.table.setSelectionBehavior(Qt.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(Qt.QAbstractItemView.SingleSelection)
        layout.addWidget(self.table)
        for column, value in mapping.items():
            self.add_row(column, value)
        if not mapping:
            self.add_row()

        buttons = Qt.QDialogButtonBox(Qt.QDialogButtonBox.Ok | Qt.QDialogButtonBox.Cancel)
        buttons.button(Qt.QDialogButtonBox.Ok).setText("确定")
        buttons.button(Qt.QDialogButtonBox.Cancel).setText("取消")
        buttons.addButton("添加样品列", Qt.QDialogButtonBox.ActionRole).clicked.connect(lambda: self.add_row())
        buttons.addButton("移除选中列", Qt.QDialogButtonBox.ActionRole).clicked.connect(self.remove_row)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def add_row(self, column="", value="mg/L"):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, Qt.QTableWidgetItem(column))
        units = Qt.QComboBox()
        units.addItems(["mg/L", "µg/L", "ng/L", "g/L"])
        units.setCurrentText(value)
        self.table.setCellWidget(row, 1, units)
        self.table.setCurrentCell(row, 0)

    def remove_row(self):
        if self.table.currentRow() >= 0:
            self.table.removeRow(self.table.currentRow())

    def accept(self):
        mapping = {}
        for row in range(self.table.rowCount()):
            column = self.table.item(row, 0).text().strip().upper()
            if not column:
                continue
            if not COLUMN_PATTERN.fullmatch(column) or column in mapping:
                Qt.QMessageBox.warning(self, "检查浓度列", "请填写不重复的 Excel 列字母。")
                return
            mapping[column] = self.table.cellWidget(row, 1).currentText()
        if mapping and not self.water.isChecked():
            Qt.QMessageBox.warning(self, "确认适用介质", "请确认水中阈值适用，再计算 OAV。")
            return
        self.mapping = mapping
        super().accept()


def show_alignment_preview(filename, parent):
    from openpyxl import load_workbook

    workbook = load_workbook(filename, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        rows = sheet.iter_rows(max_row=min(sheet.max_row, 501), values_only=True)
        headers = next(rows)
        data = list(rows)
        total = sum(part.max_row - 1 for part in workbook.worksheets)
    finally:
        workbook.close()

    dialog = Qt.QDialog(parent)
    dialog.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    dialog.setWindowTitle("对齐分组预览")
    dialog.resize(975, 460)
    layout = Qt.QVBoxLayout(dialog)
    table = Qt.QTableWidget(len(data), len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(Qt.QAbstractItemView.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.verticalHeader().hide()
    for row, values in enumerate(data):
        for column, value in enumerate(values):
            if value is not None:
                table.setItem(row, column, Qt.QTableWidgetItem(str(value)))
    table.horizontalHeader().setSectionResizeMode(Qt.QHeaderView.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    if total > len(data):
        layout.addWidget(Qt.QLabel(f"显示前 {len(data)} 项。完整的 {total} 项已写入预览工作簿。"))
    layout.addWidget(table)
    close = Qt.QPushButton("返回任务")
    close.clicked.connect(dialog.close)
    layout.addWidget(close, alignment=QtCore.Qt.AlignRight)
    dialog.open()
