# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A patient case: the same patient's study models at several time points.

A time point ("stage") can be a treatment record (T0, T1), an aligner
step, or a set-up. Each stage is a full StudyModel with its own reference
frame. Comparisons between stages are made in each stage's own frame, so
the result depends on that frame being the same anatomical reference in
both stages (for example the Align tool's occlusal frame, or a frame
superimposed on the rugae). Choosing the reference is a clinical decision
made when building the frames, not here.

Movement signs (docs/developer/object-model.md), mirrored so that a value
means the same thing on every tooth:
  transverse       + = away from the midline (buccal / expansion)
  anteroposterior  + = anterior
  vertical         + = extrusion (toward the occlusal plane)
  rotation / tipping change: same signs as measures/tooth_angles.py
"""
from dataclasses import dataclass, field

from mathutils import Vector

from .anatomy import NOT_IN_TOOTH_MOTION
from .geometry import rigid_fit, rotation_angle
from .measures.tooth_angles import rotation, tipping


def clinical_movement(tooth_id, local_vector):
    """Turn a movement in frame axes (+x = patient's right, +y = anterior,
    +z = superior) into the mirrored clinical signs above. Returns a dict
    with 'transverse', 'anteroposterior', 'vertical' in mm."""
    v = Vector(local_vector)
    return {
        "transverse": v.x if tooth_id.side == "right" else -v.x,
        "anteroposterior": v.y,
        "vertical": -v.z if tooth_id.arch == "upper" else v.z,
    }


@dataclass
class Case:
    name: str = ""
    stages: dict = field(default_factory=dict)    # label -> StudyModel, in time order

    def add_stage(self, label, model):
        if label in self.stages:
            raise ValueError(f"Stage {label!r} already exists in case {self.name!r}.")
        self.stages[label] = model
        return model

    def stage(self, label):
        if label not in self.stages:
            raise KeyError(f"No stage {label!r} in case {self.name!r} "
                           f"(stages: {', '.join(self.stages) or 'none'}).")
        return self.stages[label]

    @property
    def labels(self):
        return list(self.stages)

    # --- movement of one tooth between two stages -------------------------
    def _local_landmarks(self, label, tooth_name):
        model = self.stage(label)
        tooth = model.tooth(tooth_name)
        return {n: model.frame.to_local(p) for n, p in tooth.landmarks.items()}

    def landmark_displacement(self, tooth_name, landmark, start, end):
        """How far one landmark moved from stage `start` to stage `end`,
        as a Vector (x, y, z) in frame axes (mm), NOT mirrored.
        For the clinical signs use landmark_movement()."""
        a = self.stage(start).frame.to_local(self.stage(start).tooth(tooth_name).landmark(landmark))
        b = self.stage(end).frame.to_local(self.stage(end).tooth(tooth_name).landmark(landmark))
        return b - a

    def landmark_movement(self, tooth_name, landmark, start, end):
        """Movement of one landmark with the clinical, mirrored signs:
        {'transverse', 'anteroposterior', 'vertical'} in mm."""
        tooth_id = self.stage(start).tooth(tooth_name).id
        return clinical_movement(tooth_id, self.landmark_displacement(tooth_name, landmark, start, end))

    def common_landmarks(self, tooth_name, start, end):
        """Landmark names placed on the tooth in both stages (sorted), without
        the ones that tooth_motion() does not use."""
        a = self.stage(start).tooth(tooth_name).landmarks
        b = self.stage(end).tooth(tooth_name).landmarks
        return sorted((set(a) & set(b)) - set(NOT_IN_TOOTH_MOTION))

    def tooth_motion(self, tooth_name, start, end):
        """The tooth's movement as one rigid move (4x4 matrix in frame
        coordinates), fitted to all landmarks the tooth has in both
        stages (at least 3, not on one line). This is what an aligner
        stage or a T0->T1 comparison needs.

        Returns a dict:
          matrix      4x4 rigid move (frame coordinates)
          rotation    total rotation in degrees (0..180), any axis
          translation movement of the centre of the common landmarks
                      (Vector in frame axes, mm, not mirrored)
          movement    the same movement with clinical signs:
                      {'transverse', 'anteroposterior', 'vertical'} (mm)
          rotation_change, tipping_change
                      change in rotation / tipping (degrees, signed as in
                      tooth_angles), or None if a needed landmark is missing
          residual    largest distance (mm) between a moved T-start landmark
                      and its T-end position: large = landmarks not placed
                      consistently, or the crown changed shape
          landmarks   the landmark names used
        """
        names = self.common_landmarks(tooth_name, start, end)
        a = self._local_landmarks(start, tooth_name)
        b = self._local_landmarks(end, tooth_name)
        src = [a[n] for n in names]
        dst = [b[n] for n in names]
        if len(names) < 3:
            raise ValueError(f"{tooth_name}: only {len(names)} landmark(s) in both stages "
                             f"{start!r} and {end!r}; at least 3 are needed.")
        m = rigid_fit(src, dst)
        centre_a = sum(src, Vector()) / len(src)
        centre_b = sum(dst, Vector()) / len(dst)
        residual = max((m @ p - q).length for p, q in zip(src, dst))
        tooth_id = self.stage(start).tooth(tooth_name).id
        return {"matrix": m, "rotation": rotation_angle(m),
                "translation": centre_b - centre_a,
                "movement": clinical_movement(tooth_id, centre_b - centre_a),
                "rotation_change": self._angle_change(rotation, tooth_name, start, end),
                "tipping_change": self._angle_change(tipping, tooth_name, start, end),
                "residual": residual, "landmarks": names}

    def _angle_change(self, measure, tooth_name, start, end):
        try:
            values = [measure(self.stage(s).tooth(tooth_name), self.stage(s).frame)
                      for s in (start, end)]
        except (LookupError, ValueError):
            return None
        change = values[1] - values[0]
        return (change + 180.0) % 360.0 - 180.0     # keep within -180..180

    def measure_over_time(self, measure, *args):
        """Run one measurement on every stage: {label: value}.
        `measure` is called as measure(model, *args)."""
        return {label: measure(model, *args) for label, model in self.stages.items()}

    def __repr__(self):
        return f"Case({self.name!r}, stages={self.labels})"
