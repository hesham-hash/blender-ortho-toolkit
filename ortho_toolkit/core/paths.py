# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Output paths (no bpy, tested with pytest).

v0.12.1: the YAML output settings (Preferences "Measurements YAML Folder",
Measurements / Case "Output Folder") pick a FOLDER. The
toolkit adds the file name itself, the same name it always used.

A value that already ends in .yaml or .yml (older .blend files and
preferences, the scripts and the tests) is still used as the file itself,
so nothing that worked before changes.
"""
import os
import re

YAML_EXTENSIONS = (".yaml", ".yml")


def is_yaml_file(path):
    """True when the path names a YAML file rather than a folder."""
    return path.lower().endswith(YAML_EXTENSIONS)


def name_only(path):
    """The file name of a path, without its folders (folder names can
    identify a patient). Takes Linux, Windows and Blender ("//") paths on
    either system: a case file made on Windows may be opened on Linux.

    "//..\\Smith\\T1.blend" -> "T1.blend"
    """
    return path.replace("\\", "/").rpartition("/")[2]


def without_folder(text, folder):
    """`text` (an error message) with `folder` left out of the paths in it:
    'Cannot read "/data/Smith/T0.blend"' -> 'Cannot read "T0.blend"'.
    Any mix of / and \\ separators is found."""
    folder = folder.rstrip("\\/")
    if not folder:
        return text
    separator = r"[\\/]+"
    names = [re.escape(name) for name in re.split(separator, folder)]
    return re.sub(separator.join(names) + separator, "", text)


def path_inside(path, folder):
    """`path` relative to `folder` (with "/") when it is inside it, otherwise
    only its file name, so the folders above are never shown."""
    start = os.path.join(folder, "")
    if os.path.normcase(path).startswith(os.path.normcase(start)):
        return path[len(start):].replace(os.sep, "/")
    return name_only(path)


def yaml_file_in(folder_or_file, file_name):
    """The YAML file to write.

    folder_or_file: what the setting holds. A folder (e.g. "//../model/",
    "C:\\cases\\", "/data/cases") gets file_name added; a path ending in
    .yaml/.yml is returned unchanged.

    The folder's own separator is kept ("/" or "\\"); with none at the end,
    "/" is added, which works on Linux and Windows and in Blender's "//"
    (relative to the .blend file) paths.
    """
    if is_yaml_file(folder_or_file):
        return folder_or_file
    if folder_or_file.endswith(("/", "\\")):
        return folder_or_file + file_name
    return folder_or_file + "/" + file_name


def written_files(pdf_path, yaml_path, pdf_failed=False, extra_files=()):
    """The files one Measurements export wrote, as full paths (shown in the
    panel after Export). Only shows where the files went; it does not
    change where they are written.

    pdf_path: the PDF path, or None (unsaved .blend file).
    pdf_failed: True when the PDF could not be written.
    extra_files: what your own extra report wrote (core/extra_report.py)."""
    files = []
    if pdf_path and not pdf_failed:
        files.append(os.path.abspath(pdf_path))
    files.append(os.path.abspath(yaml_path))
    files.extend(extra_files)
    return files


def by_folder(files):
    """[(folder, [file names])] in the order the folders first appear."""
    groups = {}
    for path in files:
        folder, name = os.path.split(path)
        groups.setdefault(folder, []).append(name)
    return list(groups.items())
