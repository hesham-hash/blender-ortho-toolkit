# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A single tooth: who it is, where its landmarks are, and how it sits.

A Tooth is plain data. It does not read or write the Blender scene;
blender/model_io.py fills it in. Landmark positions are world coordinates
(mathutils.Vector) at the moment the model was read.

"Living" part: every tooth can be moved as a whole with transform(),
which moves its landmarks and its pose together. Later tools
(segmentation, aligner staging, CBCT superimposition) will add their
data to `attachments` and move it the same way.
"""
from dataclasses import dataclass, field
from typing import Optional

from mathutils import Matrix, Vector

from .anatomy import LANDMARKS, ToothId, landmark_name


class MissingLandmark(LookupError):
    """A measurement needed a landmark that was not placed.
    The message names the landmark, e.g. "Missing landmark: UR6_mesial"."""


@dataclass
class Tooth:
    id: ToothId
    # landmark name ("mesial", "cusp_tip", ...) -> world position
    landmarks: dict = field(default_factory=dict)
    # 4x4 matrix: the tooth's own crown frame -> world. None until a tool
    # defines it (e.g. from segmentation). transform() keeps it in step.
    pose: Optional[Matrix] = None
    # Anything a later tool wants to hang on the tooth, by name.
    # e.g. {"crown_mesh": "UR6_crown"}. Not used by any measurement yet.
    attachments: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.id, ToothId):
            self.id = ToothId.parse(self.id)
        self.landmarks = {k: Vector(v) for k, v in self.landmarks.items()}

    # --- identity shortcuts -------------------------------------------
    @property
    def name(self):
        return self.id.name

    @property
    def tooth_type(self):
        return self.id.tooth_type

    # --- landmarks ----------------------------------------------------
    def landmark(self, name):
        """World position of one landmark (a copy).
        Raises MissingLandmark if it was not placed."""
        if name not in self.landmarks:
            raise MissingLandmark(f"Missing landmark: {landmark_name(self.id, name)}")
        return self.landmarks[name].copy()

    def has(self, *names):
        """True if every one of the named landmarks is placed."""
        return all(n in self.landmarks for n in names)

    def set_landmark(self, name, position):
        landmark_name(self.id, name)          # validates the spelling
        self.landmarks[name] = Vector(position)

    def expected_landmarks(self):
        """The landmark names the standard list has for this tooth type."""
        return LANDMARKS[self.tooth_type]

    def missing_landmarks(self):
        """Standard landmarks for this tooth type that are not placed."""
        return [n for n in self.expected_landmarks() if n not in self.landmarks]

    def unknown_landmarks(self):
        """Placed landmarks that are not in the standard list for this
        tooth type (often a typo, e.g. 'cusp_tip' on an incisor)."""
        expected = set(self.expected_landmarks())
        return sorted(n for n in self.landmarks if n not in expected)

    # --- moving the tooth ---------------------------------------------
    def transform(self, matrix):
        """Move the whole tooth by a 4x4 world matrix (in place):
        every landmark, and the pose if there is one."""
        matrix = Matrix(matrix)
        for name, p in self.landmarks.items():
            self.landmarks[name] = matrix @ p
        if self.pose is not None:
            self.pose = matrix @ self.pose

    def __repr__(self):
        return f"Tooth({self.name}, {len(self.landmarks)} landmarks)"
