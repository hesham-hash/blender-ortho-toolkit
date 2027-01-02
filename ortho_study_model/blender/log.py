# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Log file for errors and warnings (v0.6.0).

Before, errors went only to Blender's system console, which on Windows is
hidden and lost when Blender closes. Now every ERROR / WARNING an operator
shows, and every unexpected crash (with its traceback), is also written to

    <Blender user folder>/extensions/.user/<repo>/ortho_study_model/logs/ortho_study_model.log

(Preferences > Add-ons > OrthoStudyModel shows the exact path and has an
"Open Log Folder" button.) When the code is not installed as an extension
(e.g. the tests) the log goes to the system temp folder instead.

The file is kept small: at 1 MB it is renamed to ortho_study_model.log.1 and a
new one is started (3 old files are kept).

How the tools use it:
    @logged                                   on every operator's execute()
    report(self, {'ERROR'}, "message")        instead of self.report(...)
Both do exactly what Blender did before (same message in the status bar
and the console, same return value, the same exception is raised again);
they only add the log line. (A plain self.report can't be intercepted:
Blender looks up its own report function first.)
"""
import functools
import logging
import logging.handlers
import os
import platform
import tempfile

import bpy

from ..core.settings import SettingsError
from ..core.version import toolkit_version

LOG_FILE_NAME = "ortho_study_model.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 3

# Top package name ("bl_ext.user_default.ortho_study_model" when installed).
PACKAGE = __package__.rpartition(".")[0]

logger = logging.getLogger("ortho_study_model")
logger.setLevel(logging.INFO)
logger.propagate = False         # console output stays exactly as before

_handler = None
_header_written = False


def log_folder():
    """Folder of the log file (created if needed)."""
    try:
        return bpy.utils.extension_path_user(PACKAGE, path="logs", create=True)
    except ValueError:           # not installed as an extension (tests)
        folder = os.path.join(tempfile.gettempdir(), "ortho_study_model_logs")
        os.makedirs(folder, exist_ok=True)
        return folder


def log_path():
    return os.path.join(log_folder(), LOG_FILE_NAME)


def _write_header():
    """First line of each Blender session that logs something: versions and
    system, so a log sent by e-mail says where it came from."""
    global _header_written
    if not _header_written:
        _header_written = True
        logger.info("---- session: OrthoStudyModel %s, Blender %s, %s",
                    toolkit_version(), bpy.app.version_string, platform.platform())


def _blend_name():
    return os.path.basename(bpy.data.filepath) if bpy.data.filepath else "(unsaved file)"


def log(level, message):
    """Write one line to the log file (level: logging.ERROR, WARNING, INFO)."""
    _write_header()
    logger.log(level, "%s | %s", _blend_name(), message)


def report(operator, report_type, message):
    """Same as operator.report(report_type, message), and ERROR / WARNING
    messages are also written to the log file."""
    if "ERROR" in report_type:
        log(logging.ERROR, f"{type(operator).bl_idname}: {message}")
    elif "WARNING" in report_type:
        log(logging.WARNING, f"{type(operator).bl_idname}: {message}")
    operator.report(report_type, message)


def logged(execute):
    """Decorator for an operator's execute(): an unexpected error is written
    to the log with its traceback, then raised again exactly as before
    (except settings deleted by an old add-on: a clear message, v0.12.1; and
    a mistake in the settings file: its message, and nothing is exported)."""
    @functools.wraps(execute)
    def wrapper(self, context):
        try:
            return execute(self, context)
        except SettingsError as error:
            report(self, {'ERROR'}, str(error))
            return {'CANCELLED'}
        except Exception as error:
            _write_header()
            logger.exception("%s | %s: unexpected error", _blend_name(), type(self).bl_idname)
            # v0.12.1: settings deleted by an old add-on (see old_addons.py):
            # say what to do instead of showing a traceback.
            from .old_addons import missing_settings
            if isinstance(error, AttributeError) and missing_settings():
                self.report({'ERROR'}, "OrthoStudyModel settings were deleted by an old add-on "
                                       "being disabled. Remove the old add-ons and restart Blender.")
                return {'CANCELLED'}
            raise
    return wrapper


class ORTHO_OT_OpenLogFolder(bpy.types.Operator):
    """Open the folder that holds the OrthoStudyModel log file"""
    bl_idname = "ortho.open_log_folder"
    bl_label = "Open Log Folder"

    def execute(self, context):
        bpy.ops.wm.path_open(filepath=log_folder())
        return {'FINISHED'}


def register():
    global _handler
    if _handler is None:
        # delay=True: the file is only created when something is logged.
        _handler = logging.handlers.RotatingFileHandler(
            log_path(), maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT,
            encoding="utf-8", delay=True)
        _handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
        logger.addHandler(_handler)
    bpy.utils.register_class(ORTHO_OT_OpenLogFolder)


def unregister():
    # Close the file, otherwise Windows can't update or remove the extension.
    global _handler, _header_written
    bpy.utils.unregister_class(ORTHO_OT_OpenLogFolder)
    if _handler is not None:
        logger.removeHandler(_handler)
        _handler.close()
        _handler = None
    _header_written = False
