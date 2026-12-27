# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Snap to Face by default.

Blender starts every new file with the snap target "Increment". The
landmarks belong on the surface of the casts, so the toolkit changes that to
"Face" once per file, when a case is started or its points are worked on
(New Empty File, Import Models, the Add Points buttons, Previous / Next).

Only the target is set. Snapping itself is not switched on: use the magnet
button, or hold Ctrl while moving, as always.
"""

BLENDER_DEFAULT = {'INCREMENT'}


def snap_to_face_once(scene):
    """Set the snap target of `scene` to Face, the first time only, and only
    if it is still Blender's own default. A target chosen by the user, before
    or after, is never changed. Returns True if the target was changed."""
    settings = scene.ortho_landmark_setup
    if settings.snap_target_set:
        return False
    settings.snap_target_set = True             # saved in the .blend file
    if scene.tool_settings.snap_elements != BLENDER_DEFAULT:
        return False
    scene.tool_settings.snap_elements = {'FACE'}
    return True
