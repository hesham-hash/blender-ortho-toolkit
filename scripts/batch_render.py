# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the views of a whole folder of .blend files without opening
Blender's window.

Linux:
    blender -b --factory-startup --python scripts/batch_render.py -- /path/to/cases --board
Windows (one line):
    "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" -b --factory-startup
        --python scripts\\batch_render.py -- D:\\cases

Everything after `--` is for this script:
    FOLDER           folder with the .blend files
    --recursive      also look in sub-folders
    --views WHICH    "all" (default since v0.8.0): the 5 main views;
                     "ticked": the views ticked in each file's Render panel,
                     exactly like pressing Render Selected Views there;
                     or a list, e.g. "frontal,upper,lower"
    --out DIR        put each case's images in DIR/<case name>/ instead of the
                     file's own Output Folder
    --board          also make board.png (Render > Board, with the file's layout)
    --settings FILE  use your settings file (docs/preferences.md): its render_folder
                     and full_path_in_reports

For each file it does what the Render panel's buttons do (same code, same
camera fitting, same aspect ratio), with the settings saved in that file.
The photos of each analysis are saved too if the file has "Also Save
Analysis Photos" ticked (it is by default).
Nothing is saved: the .blend files are never changed.

Without --out, the images go to the file's Output Folder; if that field is
empty, to the render_folder of --settings, or else to the toolkit's default
folder (//, the folder of each .blend). The folder set in Preferences is NOT
used here, because --factory-startup starts Blender without your preferences.

It uses the toolkit in this folder (ortho_study_model/ next to scripts/), not the
installed extension. Errors also go to the toolkit's log file. Exit code 1 if any
file failed.
"""
import argparse
import logging
import os
import sys
import time

import bpy

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from batch_measure import ensure_yaml, find_blend_files  # noqa: E402


def script_arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="batch_render.py",
                                     description="Render the views of a folder of .blend files.")
    parser.add_argument("folder")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--views", default="all")      # v0.8.0 (question 7)
    parser.add_argument("--out", default=None)
    parser.add_argument("--board", action="store_true")
    parser.add_argument("--settings", default="")
    return parser.parse_args(argv)


def render_case(scene, views, out_dir, board):
    """Render one opened file. Returns the output folder."""
    from ortho_study_model.blender.preferences import render_output_dir
    from ortho_study_model.core.render_views import CAMERAS, view_prop_name
    if views is not None:
        for name in CAMERAS:
            setattr(scene, view_prop_name(name), name in views)
    if out_dir is not None:
        scene.dental_output_dir = out_dir
    bpy.ops.dental.render_selected_views()     # raises RuntimeError on an error report
    if board:
        bpy.ops.dental.make_render_board()
    return bpy.path.abspath(render_output_dir(scene))


def main():
    args = script_arguments()
    folder = os.path.abspath(args.folder)
    files = find_blend_files(folder, args.recursive)
    if not files:
        print(f"No .blend files in {folder}")
        return 1

    if args.settings:
        ensure_yaml()
    import ortho_study_model
    ortho_study_model.register()
    from ortho_study_model.blender.preferences import use_settings_file
    from ortho_study_model.blender.log import log
    from ortho_study_model.core.batch import case_output_dir, parse_views
    from ortho_study_model.core.render_views import CAMERAS

    try:
        use_settings_file(args.settings)
        views = parse_views(args.views, list(CAMERAS))
    except ValueError as e:
        print(e)
        return 1

    failed = 0
    for number, path in enumerate(files, 1):
        name = os.path.relpath(path, folder).replace(os.sep, "/")
        out_dir = case_output_dir(os.path.abspath(args.out), name) if args.out else None
        start = time.time()
        try:
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
            where = render_case(bpy.context.scene, views, out_dir, args.board)
            print(f"[{number}/{len(files)}] {name}: done in {time.time() - start:.0f} s -> {where}")
        except Exception as e:        # one bad file must not stop the batch
            failed += 1
            message = str(e).strip()
            log(logging.ERROR, f"batch_render: {name}: {message}")
            print(f"[{number}/{len(files)}] {name}: FAILED ({message})")

    print(f"\n{len(files)} file(s), {failed} failed.")
    ortho_study_model.unregister()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
