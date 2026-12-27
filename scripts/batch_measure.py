# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure a whole folder of .blend files without opening Blender's window,
and write ONE CSV table (one row per case).

Linux:
    blender -b --factory-startup --python scripts/batch_measure.py -- /path/to/cases
Windows (one line):
    "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" -b --factory-startup
        --python scripts\\batch_measure.py -- D:\\cases

Everything after `--` is for this script:
    FOLDER              folder with the .blend files
    --out FILE.csv      where to write the table (default: FOLDER/measurements.csv)
    --recursive         also look in sub-folders
    --decimals N        round the CSV values (default: full precision, as calculated)
    --no-yaml           do not write the YAML report of each case
    --full-paths        write full paths in the CSV and the YAML reports (default:
                        file names only, because folder names can identify a patient)
    --settings FILE     use your settings file (docs/preferences.md): its folder and
                        file name for the YAML reports, its full_path_in_reports, and
                        its extra_report, which is run for each case after the YAML

What it does for each file: opens it, measures exactly as the Export button of
the Measurements panel does (same code, same landmarks), adds one row, and
(since v0.8.0) writes that case's YAML report exactly as the Export button
would: same file (the file's Output Folder, or if that is empty
T0_measurements.yaml next to T0.blend; an existing YAML there is REPLACED), same content,
rounded to 2 decimals. The PDF report is not written. Old landmark names are
converted in memory as when you open the file yourself. The .blend files are
never saved or changed.

It uses the toolkit in this folder (ortho_toolkit/ next to scripts/), not the
installed extension; --factory-startup keeps the installed one out of the way.
Errors also go to the toolkit's log file (see Preferences; with
--factory-startup it is the system temp folder, ortho_toolkit_logs/).
"""
import argparse
import glob
import logging
import os
import sys

import bpy

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)


def script_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="batch_measure.py",
                                     description="Measure a folder of .blend files into one CSV.")
    parser.add_argument("folder")
    parser.add_argument("--out", default=None)
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--decimals", type=int, default=None)
    parser.add_argument("--no-yaml", action="store_true")
    parser.add_argument("--full-paths", action="store_true")
    parser.add_argument("--settings", default="")
    return parser.parse_args(argv)


def find_blend_files(folder, recursive):
    pattern = os.path.join(folder, "**", "*.blend") if recursive else os.path.join(folder, "*.blend")
    return sorted(glob.glob(pattern, recursive=recursive))


def ensure_yaml():
    """PyYAML for the YAML reports. With --factory-startup the installed
    extension's PyYAML is not loaded, so use the wheel bundled in
    ortho_toolkit/wheels/ (its pure-Python part works on Linux and Windows)."""
    try:
        import yaml  # noqa: F401
    except ImportError:
        wheels = sorted(glob.glob(os.path.join(REPO, "ortho_toolkit", "wheels", "pyyaml-*.whl")))
        if not wheels:
            raise
        sys.path.insert(0, wheels[0])
        import yaml  # noqa: F401


def write_case_yaml(scene, data):
    """Write the case's YAML report where the Export button writes it.
    Same as tools/measurements.export_measurements, without measuring twice.
    Returns the path."""
    from ortho_toolkit.blender.preferences import measurements_yaml_path
    from ortho_toolkit.core.measurements import rounded
    from ortho_toolkit.core.report import write_yaml
    path = os.path.normpath(bpy.path.abspath(measurements_yaml_path(scene)))
    write_yaml(rounded(data), path)
    return path


def write_case_extra_report(data, yaml_path, script):
    """Run the user's extra report for the case, as the Export button does.
    Returns the files it wrote."""
    from ortho_toolkit.core.analyses import run_all
    from ortho_toolkit.core.extra_report import run_extra_report
    from ortho_toolkit.core.measurements import rounded
    from ortho_toolkit.core.version import toolkit_version
    return run_extra_report(script, run_all(rounded(data)), yaml_path, toolkit_version())


def error_text(error, path, full_paths):
    """What went wrong, for the CSV: without --full-paths, no folders."""
    from ortho_toolkit.core.paths import without_folder
    if full_paths:
        return str(error).strip()
    if isinstance(error, OSError) and error.strerror:
        return error.strerror               # e.g. "Permission denied", without the path
    return without_folder(str(error).strip(), os.path.dirname(path))


def main():
    args = script_arguments()
    folder = os.path.abspath(args.folder)
    out = os.path.abspath(args.out) if args.out else os.path.join(folder, "measurements.csv")
    files = find_blend_files(folder, args.recursive)
    if not files:
        print(f"No .blend files in {folder}")
        return 1

    if args.settings or not args.no_yaml:
        ensure_yaml()
    import ortho_toolkit
    ortho_toolkit.register()
    from ortho_toolkit.blender.preferences import file_settings, use_settings_file
    from ortho_toolkit.core.settings import SettingsError
    try:
        use_settings_file(args.settings)
    except SettingsError as e:
        print(e)
        return 1
    full_paths = args.full_paths or file_settings().get("full_path_in_reports", False)
    extra_report = file_settings().get("extra_report")
    from ortho_toolkit.blender.log import log
    from ortho_toolkit.core.batch import csv_row, failed_row, write_csv
    from ortho_toolkit.core.paths import path_inside
    from ortho_toolkit.tools.measurements import gather_scene_measurements

    rows = []
    written_by = {}         # path of a written file -> the case that wrote it

    def warn_if_replaced(path, name):
        if path in written_by:
            print(f"    WARNING: {os.path.basename(path)} of {written_by[path]} was replaced "
                  f"(both cases write {path})")
        written_by[path] = name

    for number, path in enumerate(files, 1):
        name = os.path.relpath(path, folder).replace(os.sep, "/")
        try:
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
            data, errors = gather_scene_measurements()
            if full_paths:
                data["meta"]["blend_path"] = path
            row = csv_row(name, data, errors, args.decimals)
            if not args.no_yaml:
                try:
                    yaml_path = write_case_yaml(bpy.context.scene, data)
                    row["yaml"] = yaml_path if full_paths else path_inside(yaml_path, folder)
                except Exception as e:      # the CSV row is still good
                    row["yaml"] = "failed: " + error_text(e, path, full_paths)
                    log(logging.ERROR, f"batch_measure: {name}: YAML not written: {e}")
                else:
                    warn_if_replaced(yaml_path, name)
                    if extra_report:
                        try:
                            for file in write_case_extra_report(data, yaml_path, extra_report):
                                warn_if_replaced(file, name)
                        except Exception as e:      # the YAML and the CSV row are still good
                            log(logging.ERROR, f"batch_measure: {name}: extra report: {e}")
                            print(f"    extra report not written: {e}")
            print(f"[{number}/{len(files)}] {name}: {len(errors)} missing"
                  + (f", YAML {row['yaml']}" if "yaml" in row else ""))
        except Exception as e:        # one bad file must not stop the batch
            message = str(e).strip()
            row = failed_row(name, error_text(e, path, full_paths))
            log(logging.ERROR, f"batch_measure: {name}: {message}")
            print(f"[{number}/{len(files)}] {name}: FAILED ({message})")
        rows.append(row)

    write_csv(rows, out)
    failed = sum(1 for r in rows if r["status"] != "ok")
    print(f"\n{len(rows)} file(s) measured, {failed} failed. Table: {out}")
    ortho_toolkit.unregister()
    return 0


if __name__ == "__main__":
    sys.exit(main())
