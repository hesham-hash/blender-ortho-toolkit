# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own report, written after every measurements export. No bpy.

The settings file (core/settings.py) can name a Python file of yours,
`extra_report`. After the YAML and the PDF are written, its function is called:

    def write_report(results, yaml_path, version):
        ...
        return [paths of the files it wrote]

    results      the analyses (core/analyses.Results), from the same rounded
                 values as the YAML and the PDF
    yaml_path    the measurements YAML that was just written
    version      the version of the toolkit, e.g. "0.13.0"

docs/report.md has an example.
"""
import os
import traceback
import types

from .paths import name_only


class ExtraReportError(Exception):
    """The script failed. The message gives its file name and line."""


def _where(error, script):
    """The last line of the script itself that was running, or None."""
    if isinstance(error, SyntaxError) and error.filename == script:
        return error.lineno
    lines = [frame.lineno for frame in traceback.extract_tb(error.__traceback__)
             if frame.filename == script]
    return lines[-1] if lines else None


def run_extra_report(script, results, yaml_path, version):
    """Run the script's write_report(). Returns the files it wrote (full paths).
    The script is read again every time, so a change in it works at once."""
    name = name_only(script)
    module = types.ModuleType("ortho_extra_report")
    module.__file__ = script
    try:
        with open(script, "rb") as f:
            exec(compile(f.read(), script, "exec"), module.__dict__)
        write_report = getattr(module, "write_report", None)
        if write_report is None:
            raise ExtraReportError(f"{name}: it has no function write_report")
        files = write_report(results, yaml_path, version) or []
        return [os.path.abspath(path) for path in files]
    except ExtraReportError:
        raise
    except (Exception, SystemExit) as e:       # noqa: BLE001 (any mistake in the script)
        line = _where(e, script)
        raise ExtraReportError(f"{name}{f', line {line}' if line else ''}: "
                               f"{type(e).__name__}: {e}") from e
