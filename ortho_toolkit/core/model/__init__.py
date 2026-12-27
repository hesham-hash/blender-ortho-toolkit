# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Dental object model: teeth, arches, study models and cases as plain,
testable data (merged from the separate ortho_model package, v0.10.0).

No bpy here. Reading from the Blender scene is in blender/model_io.py and
blender/case_stages.py.
"""
from .anatomy import LANDMARKS, ToothId, landmark_name, split_landmark_name
from .arch import Arch
from .case import Case
from .geometry import (Frame, Line, Plane, angle_between, rigid_fit,
                       rotation_angle, signed_angle_about)
from .model import StudyModel
from .tooth import MissingLandmark, Tooth

__all__ = [
    "LANDMARKS", "ToothId", "landmark_name", "split_landmark_name",
    "Arch", "Case", "Frame", "rigid_fit", "rotation_angle", "Line", "Plane", "angle_between", "signed_angle_about",
    "StudyModel", "MissingLandmark", "Tooth",
]
