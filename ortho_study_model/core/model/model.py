# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A study model: upper arch + lower arch + the reference frame.

The frame says where "occlusal plane / midsagittal / coronal" are.
By default it is the Blender world axes, which is correct once the
model has been aligned with the Align tool. If the model is not
aligned, pass the frame from core.occlusal_frame:

    from ortho_study_model.core.occlusal_frame import compute_occlusal_frame
    frame = Frame.from_axes(*compute_occlusal_frame(a, r, l, s))
"""
from dataclasses import dataclass, field

from mathutils import Matrix, Vector

from .anatomy import ToothId, split_landmark_name
from .arch import Arch
from .geometry import Frame


@dataclass
class StudyModel:
    name: str = ""
    upper: Arch = field(default_factory=lambda: Arch("upper"))
    lower: Arch = field(default_factory=lambda: Arch("lower"))
    frame: Frame = field(default_factory=Frame.world)
    # Other named points that don't belong to a tooth, e.g. the
    # "occlusalplane.anterior" landmarks of the Align tool.
    points: dict = field(default_factory=dict)
    attachments: dict = field(default_factory=dict)

    def arch(self, which):
        """'upper' or 'lower' -> Arch."""
        if which == "upper":
            return self.upper
        if which == "lower":
            return self.lower
        raise ValueError(f"arch must be 'upper' or 'lower', not {which!r}")

    def tooth(self, name):
        """Tooth from either arch: model.tooth('LL3')."""
        tooth_id = name if isinstance(name, ToothId) else ToothId.parse(name)
        return self.arch(tooth_id.arch).tooth(tooth_id)

    def landmark(self, full_name):
        """World position of a landmark by its full name: 'UR6_mesial'.
        Raises KeyError / MissingLandmark if not there."""
        parts = split_landmark_name(full_name)
        if parts is None:
            raise ValueError(f"{full_name!r} is not a landmark name like 'UR6_mesial'.")
        tooth_id, landmark = parts
        return self.tooth(tooth_id).landmark(landmark)

    def all_teeth(self):
        """Upper teeth then lower teeth, each in arch order."""
        return list(self.upper) + list(self.lower)

    def transform(self, matrix):
        """Move the whole model (teeth, extra points and frame) by a 4x4
        world matrix, in place. The matrix must be a rigid move
        (rotation + translation), as the Align tool produces."""
        matrix = Matrix(matrix)
        self.upper.transform(matrix)
        self.lower.transform(matrix)
        for k, p in self.points.items():
            self.points[k] = matrix @ Vector(p)
        rot = matrix.to_3x3()
        self.frame = Frame(matrix @ self.frame.origin,
                           (rot @ self.frame.x).normalized(),
                           (rot @ self.frame.y).normalized(),
                           (rot @ self.frame.z).normalized())

    def __repr__(self):
        return f"StudyModel({self.name!r}, upper={len(self.upper)}, lower={len(self.lower)})"
