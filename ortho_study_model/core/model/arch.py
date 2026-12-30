# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A dental arch (upper or lower): its teeth plus its scan.

Plain data, like Tooth. `mesh_name` is the name of the Blender mesh
object of the scan; it is only a label here, the mesh itself stays in
Blender.
"""
from dataclasses import dataclass, field
from typing import Optional

from mathutils import Matrix

from .anatomy import ARCHES, ToothId
from .tooth import Tooth


def _as_id(tooth):
    return tooth if isinstance(tooth, ToothId) else ToothId.parse(tooth)


@dataclass
class Arch:
    arch: str                                   # "upper" / "lower"
    teeth: dict = field(default_factory=dict)   # ToothId -> Tooth
    mesh_name: Optional[str] = None
    # Arch perimeter curve as straight pieces: [(start, end), ...] in world
    # coordinates (the curve's mesh edges, as the measurements plugin uses).
    # Empty if there is no perimeter curve.
    perimeter_edges: list = field(default_factory=list)
    attachments: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.arch not in ARCHES:
            raise ValueError(f"arch must be one of {ARCHES}, not {self.arch!r}")

    # --- teeth --------------------------------------------------------
    def add(self, tooth):
        """Add a Tooth (or a name like 'UR6' for an empty one) and return it.
        Refuses a tooth from the other arch or one already present."""
        if not isinstance(tooth, Tooth):
            tooth = Tooth(_as_id(tooth))
        if tooth.id.arch != self.arch:
            raise ValueError(f"{tooth.name} is not an {self.arch} tooth.")
        if tooth.id in self.teeth:
            raise ValueError(f"{tooth.name} is already in the {self.arch} arch.")
        self.teeth[tooth.id] = tooth
        return tooth

    def tooth(self, name):
        """The Tooth called `name` ('UR6', 16, ToothId...).
        Raises KeyError if it is not in this arch."""
        tooth_id = _as_id(name)
        if tooth_id not in self.teeth:
            raise KeyError(f"Tooth {tooth_id.name} is not in the {self.arch} arch.")
        return self.teeth[tooth_id]

    def get_or_add(self, name):
        tooth_id = _as_id(name)
        return self.teeth[tooth_id] if tooth_id in self.teeth else self.add(tooth_id)

    def __contains__(self, name):
        return _as_id(name) in self.teeth

    def __len__(self):
        return len(self.teeth)

    def __iter__(self):
        """Teeth in arch order: right side from the back to the midline,
        then left side from the midline to the back
        (e.g. UR7 ... UR1, UL1 ... UL7). Permanent before deciduous at
        the same position, supernumerary last."""
        def key(t):
            i = t.id
            order = -i.position if i.side == "right" else i.position
            return (0 if i.side == "right" else 1, order, i.deciduous, i.supernumerary)
        return iter(sorted(self.teeth.values(), key=key))

    # --- filters (each returns a list in arch order) --------------------
    def of_type(self, tooth_type):
        return [t for t in self if t.tooth_type == tooth_type]

    def side(self, side):
        return [t for t in self if t.id.side == side]

    def anterior(self):
        return [t for t in self if t.id.is_anterior]

    def posterior(self):
        return [t for t in self if not t.id.is_anterior]

    # --- moving -------------------------------------------------------
    def transform(self, matrix):
        """Move every tooth and the perimeter curve of the arch by a 4x4 world matrix (in place)."""
        matrix = Matrix(matrix)
        for t in self.teeth.values():
            t.transform(matrix)
        self.perimeter_edges = [(matrix @ a, matrix @ b) for a, b in self.perimeter_edges]

    def __repr__(self):
        return f"Arch({self.arch}, {len(self.teeth)} teeth, mesh={self.mesh_name!r})"
