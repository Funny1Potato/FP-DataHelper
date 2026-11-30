"""Run FP-DataHelper methods from a terminal."""

import argparse
import json
import math
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
if sys.flags.isolated:
    sys.path.insert(0, str(ROOT))

from method_support import CANCEL_PATH_ENV, OUTPUT_DIR_ENV, RESULT_PATH_ENV
from skill_updates import check_update


FORMULAS = {"linear": "L", "kovats": "K", "both": "B"}
AGGREGATES = {"mean": "A", "min": "MIN", "max": "MAX"}

# Older Windows Python can fail to initialize MIME types in a restricted terminal.
WINDOWS_METHOD_BOOTSTRAP = """\
import mimetypes
import runpy
import sys

try:
    mimetypes.init()
except PermissionError:
    read_registry = mimetypes.MimeTypes.read_windows_registry
    try:
        mimetypes.MimeTypes.read_windows_registry = lambda self: None
        mimetypes.init(files=[])
    finally:
        mimetypes.MimeTypes.read_windows_registry = read_registry

sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def existing_workbook(value):
    path = Path(value).resolve()
    if path.suffix.lower() != ".xlsx" or not path.is_file():
        raise argparse.ArgumentTypeError(f"Expected an existing .xlsx file: {path}")
    return path


def rt_tolerance(value):
    minutes = float(value)
    if not math.isfinite(minutes) or minutes < 0:
        raise argparse.ArgumentTypeError("Expected a finite, non-negative tolerance in minutes.")
    return minutes


def group_width(value):
    width = int(value)
    if width < 2:
        raise argparse.ArgumentTypeError("Expected at least two columns per group.")
    return width


def column_assignment(value):
    column, separator, assigned = value.partition("=")
    column = column.strip().upper()
    if not separator or not re.fullmatch(r"[A-Z]{1,3}", column) or not assigned.strip():
        raise argparse.ArgumentTypeError("Expected COLUMN=UNIT, for example B=mg/L.")
    return column, assigned.strip()


def column_map(assignments):
    mapping = dict(assignments)
    if len(mapping) != len(assignments):
        raise ValueError("Each column can be specified only once.")
    return mapping


def parser_for_methods():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--output-dir", type=Path, default=ROOT / "output",
                        help="Directory for result workbooks (default: FP-DataHelper/output)")
    common.add_argument("--input", required=True, type=existing_workbook, help="Source .xlsx file")
    commands = parser.add_subparsers(dest="command", required=True)
    update = commands.add_parser("check-update", help="Check GitHub for a published update", allow_abbrev=False)
    update.add_argument("--skill-dir", type=Path, help="Directory containing the installed SKILL.md")
    update.add_argument("--force", action="store_true", help="Check now, bypassing the cache and automatic-check setting")

    for name, method, help_text in (
        ("sort", "Sorter-0.1.0", "Align peaks by compound name and retention time"),
        ("ri", "RI_Calculator", "Calculate retention indices against alkane standards"),
        ("threshold-simple", "CAS_to_Threshold", "Look up stored minimum thresholds by CAS"),
        ("threshold-full", "Threshold_Full", "Look up thresholds in the full database"),
        ("silicon", "Si_Marker", "Mark names that match silicon keywords"),
        ("cas", "Name_to_CAS--AromaNexus", "Look up CAS numbers using NIST (network)"),
        ("odor", "Cb_Spider--AromaNexus", "Look up odor descriptions using ChemicalBook (Chrome and network)"),
    ):
        command = commands.add_parser(name, parents=[common], help=help_text,
                                      description=help_text, allow_abbrev=False)
        command.set_defaults(method=method, interactive=False)
        if name == "sort":
            mode = command.add_mutually_exclusive_group(required=True)
            mode.add_argument("--rt-tolerance", type=rt_tolerance, help="Alignment tolerance in minutes")
            mode.add_argument("--preview", action="store_true", help="Output detected headers and groups without sorting")
            command.add_argument("--group-width", type=group_width,
                                 help="Columns per group (modern sorter can detect this)")
            command.add_argument("--audit", action="store_true", help="Include an Alignment Review worksheet")
        if name in ("ri", "threshold-simple", "threshold-full", "odor"):
            command.add_argument("--cas-column", default="", help="CAS column letter (default: auto-detect)")
        if name in ("ri", "silicon", "cas"):
            command.add_argument("--name-column", default="", help="Name column letter (default: auto-detect)")
        if name == "ri":
            command.add_argument("--alkanes", required=True, type=existing_workbook, help="Alkane reference .xlsx file")
            command.add_argument("--formula", choices=FORMULAS, default="linear")
            command.add_argument("--aggregate", choices=AGGREGATES, default="mean")
            command.add_argument("--nist", action="store_true", help="Also query NIST when a CAS column is available")
        if name == "threshold-full":
            command.add_argument("--match", choices=("cas", "name"), help="Enable a custom lookup by CAS or name")
            command.add_argument("--selection", choices=("latest", "min", "max"))
            command.add_argument("--type-filter", choices=("all", "detection", "recognition"))
            command.add_argument("--trace", action="store_true", help="Include the actual threshold records used")
            command.add_argument("--oav-medium", choices=("water",), help="Confirm the water-based threshold is applicable")
            command.add_argument("--concentration", action="append", default=[], type=column_assignment,
                                 metavar="COLUMN=UNIT", help="Quantified concentration column for an OAV ranking")
        if name == "odor":
            command.add_argument("--interactive", action="store_true", help="Allow terminal prompts for retry or skip")
    return parser


def method_parameters(args):
    parameters = {"File": str(args.input)}
    if args.command == "sort":
        if args.preview and args.audit:
            raise ValueError("--audit applies to alignment, which requires --rt-tolerance.")
        parameters.update(Para1=str(args.rt_tolerance), Para2=str(args.group_width or ""),
                          Preview=args.preview, Audit=args.audit)
    elif args.command == "ri":
        parameters.update(Para1=str(args.alkanes), Para2=f"{FORMULAS[args.formula]},{AGGREGATES[args.aggregate]}",
                          Para3=f"{args.cas_column},{args.name_column}", Nist=args.nist)
    elif args.command in ("cas", "silicon"):
        parameters["Para1"] = args.name_column
    else:
        parameters["Para1"] = args.cas_column
        if args.command == "threshold-full":
            if any((args.match, args.selection, args.type_filter)):
                if args.match == "name" and args.cas_column:
                    raise ValueError("--cas-column applies to CAS lookup and cannot be combined with --match name.")
                parameters["ThresholdSettings"] = {
                    "match_mode": args.match or "cas",
                    "value_mode": args.selection or "latest",
                    "type_filter": args.type_filter if args.type_filter in ("detection", "recognition") else "全部",
                }
            if bool(args.concentration) != bool(args.oav_medium):
                raise ValueError("OAV requires --oav-medium water and at least one --concentration COLUMN=UNIT.")
            parameters["TraceThresholds"] = args.trace
            if args.concentration:
                parameters.update(OavColumns=column_map(args.concentration), OavMedium=args.oav_medium)
    return parameters


def run_method(args):
    parameters = method_parameters(args)
    method = ROOT / "Methods" / args.method / "__init__.py"
    embedded = ROOT / "python-3.10.11-embed-amd64" / "python.exe"
    python = embedded if os.name == "nt" and embedded.is_file() else sys.executable
    command = [str(python), "-B", "-u", "-X", "utf8"]
    if os.name == "nt":
        command.extend(("-c", WINDOWS_METHOD_BOOTSTRAP))
    output_dir = args.output_dir.resolve()
    with TemporaryDirectory(prefix="fp-datahelper-cli-") as control:
        result = Path(control) / "result.json"
        env = {**os.environ, RESULT_PATH_ENV: str(result), OUTPUT_DIR_ENV: str(output_dir)}
        env.pop(CANCEL_PATH_ENV, None)
        completed = subprocess.run(
            [*command, str(method), json.dumps(parameters)], cwd=ROOT, env=env, stdout=sys.stderr,
            stdin=None if args.interactive else subprocess.DEVNULL,
        )
        if completed.returncode:
            return completed.returncode
        if not result.is_file():
            raise ValueError("The method exited without reporting a result workbook.")
        output = Path(json.loads(result.read_text(encoding="utf-8"))["output_file"]).resolve()
        if (output.parent != output_dir or output == args.input
                or output.suffix.lower() != ".xlsx" or not output.is_file()):
            raise ValueError(f"The method did not produce a workbook in {output_dir}.")
        print(json.dumps({"output_file": str(output)}))
        return 0


def main():
    args = parser_for_methods().parse_args()
    try:
        if args.command == "check-update":
            print(json.dumps(check_update(ROOT, args.skill_dir, force=args.force)))
            return 0
        return run_method(args)
    except (OSError, TypeError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
