# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tooth names, tooth types and landmark names.

Tooth names use the quadrant style the toolkit already uses:

    U / L   upper or lower arch
    R / L   patient's right or left
    1-8     permanent tooth (1 = central incisor ... 8 = third molar)
    A-E     deciduous tooth (A = central incisor ... E = second molar)
    S       optional suffix: supernumerary / supplemental tooth

    examples: UR6, LL3, ULE, UR2S

FDI numbers (16, 33, 55, ...) are converted to and from this style.

A landmark's full name is "<tooth>_<landmark>", e.g. "UR6_mesial"
(the chosen standard). The landmark part is lowercase with
underscores.
"""
import re
from dataclasses import dataclass

ARCHES = ("upper", "lower")
SIDES = ("right", "left")
TOOTH_TYPES = ("incisor", "canine", "premolar", "molar")

_TOOTH_RE = re.compile(r"^([UL])([RL])([1-8A-E])(S?)$")
_LANDMARK_RE = re.compile(r"^([ULul][RLrl][1-8A-Ea-e][Ss]?)_([a-z][a-z0-9_]*)$")

# FDI quadrant digit for (arch, side, deciduous)
_FDI_QUADRANT = {
    ("upper", "right", False): 1, ("upper", "left", False): 2,
    ("lower", "left", False): 3, ("lower", "right", False): 4,
    ("upper", "right", True): 5, ("upper", "left", True): 6,
    ("lower", "left", True): 7, ("lower", "right", True): 8,
}
_FDI_QUADRANT_REVERSE = {v: k for k, v in _FDI_QUADRANT.items()}

_DECIDUOUS_LETTERS = "ABCDE"

_PERMANENT_TYPE = {1: "incisor", 2: "incisor", 3: "canine", 4: "premolar",
                   5: "premolar", 6: "molar", 7: "molar", 8: "molar"}
_DECIDUOUS_TYPE = {1: "incisor", 2: "incisor", 3: "canine", 4: "molar", 5: "molar"}


@dataclass(frozen=True)
class ToothId:
    """Which tooth this is. Immutable and usable as a dictionary key."""
    arch: str           # "upper" / "lower"
    side: str           # "right" / "left"
    position: int       # 1..8 permanent, 1..5 deciduous (A=1 ... E=5)
    deciduous: bool = False
    supernumerary: bool = False

    def __post_init__(self):
        if self.arch not in ARCHES:
            raise ValueError(f"arch must be one of {ARCHES}, not {self.arch!r}")
        if self.side not in SIDES:
            raise ValueError(f"side must be one of {SIDES}, not {self.side!r}")
        top = 5 if self.deciduous else 8
        if not 1 <= self.position <= top:
            raise ValueError(f"position must be 1..{top}, not {self.position!r}")

    @classmethod
    def parse(cls, name):
        """ToothId from 'UR6', 'ur6', 'ULE', 'UR2S', or an FDI number
        (16, '16', 55). Raises ValueError on anything else."""
        text = str(name).strip()
        if text.isdigit():
            return cls.from_fdi(int(text))
        m = _TOOTH_RE.match(text.upper())
        if not m:
            raise ValueError(f"Invalid tooth name {name!r}. Expected e.g. 'UR6', "
                             "'LLE', 'UR2S' or an FDI number like 16.")
        arch_c, side_c, pos_c, s = m.groups()
        deciduous = pos_c.isalpha()
        position = _DECIDUOUS_LETTERS.index(pos_c) + 1 if deciduous else int(pos_c)
        return cls(arch="upper" if arch_c == "U" else "lower",
                   side="right" if side_c == "R" else "left",
                   position=position, deciduous=deciduous,
                   supernumerary=bool(s))

    @classmethod
    def from_fdi(cls, number):
        """ToothId from an FDI two-digit number, e.g. 16 -> UR6, 75 -> LLE."""
        number = int(number)
        quadrant, position = divmod(number, 10)
        if quadrant not in _FDI_QUADRANT_REVERSE:
            raise ValueError(f"Invalid FDI number {number}: quadrant must be 1-8.")
        arch, side, deciduous = _FDI_QUADRANT_REVERSE[quadrant]
        return cls(arch, side, position, deciduous)

    @property
    def name(self):
        """'UR6', 'LLE', 'UR2S' ..."""
        pos = _DECIDUOUS_LETTERS[self.position - 1] if self.deciduous else str(self.position)
        return (("U" if self.arch == "upper" else "L")
                + ("R" if self.side == "right" else "L")
                + pos + ("S" if self.supernumerary else ""))

    @property
    def fdi(self):
        """FDI number (int), or None for a supernumerary tooth (FDI has
        no standard number for those)."""
        if self.supernumerary:
            return None
        return _FDI_QUADRANT[(self.arch, self.side, self.deciduous)] * 10 + self.position

    @property
    def tooth_type(self):
        """'incisor', 'canine', 'premolar' or 'molar'."""
        table = _DECIDUOUS_TYPE if self.deciduous else _PERMANENT_TYPE
        return table[self.position]

    @property
    def is_anterior(self):
        return self.tooth_type in ("incisor", "canine")

    def __str__(self):
        return self.name


# Landmarks we expect per tooth type. Taken unchanged from the old
# ortho_analysis_package. "facial" is the facial gingival point (the base
# of the long axis used for tipping). The toolkit's
# name converter (core/landmark_names.py) uses the same words: mesial,
# distal, facial, lingual, incisal_tip. A tooth may hold other landmark
# names too; they are kept, and listed by Tooth.unknown_landmarks() so
# typos show up.
LANDMARKS = {
    "molar": (
        "mesial", "distal", "facial", "lingual",
        "mesiobuccal_cusp", "distobuccal_cusp", "midbuccal_cusp",
        "mesiolingual_cusp", "distolingual_cusp",
        "mesial_pit", "distal_pit", "central_point", "buccal_pit", "lingual_pit",
        "lingual_groove",   # v0.10.2: first molars, for rugae area B
        "root_apex",
    ),
    "premolar": (
        "mesial", "distal", "facial", "lingual",
        "buccal_cusp", "lingual_cusp", "mesiolingual_cusp", "distolingual_cusp",
        "mesial_pit", "distal_pit", "central_point",
        "root_apex",
    ),
    "canine": (
        "mesial", "distal", "facial", "lingual",
        "cingulum", "lingual_fossa", "cusp_tip", "root_apex",
        # for core/model/canine_movement.py, see NOT_IN_TOOTH_MOTION
        "cervical_midpoint", "mesial_marginal_ridge", "distal_marginal_ridge",
    ),
    "incisor": (
        "mesial", "distal", "facial", "lingual",
        "cingulum", "lingual_fossa", "incisal_tip", "root_apex",
    ),
}


# Case.tooth_motion() fits a tooth's movement to ALL landmarks placed on it.
# These were added later for the canine movement methods. They are left out of
# that fit, so placing them does not change its values.
NOT_IN_TOOTH_MOTION = ("cervical_midpoint", "mesial_marginal_ridge", "distal_marginal_ridge")


# The crown tip used for each tooth type's long axis (tipping).
CROWN_TIP = {
    "molar": "mesiobuccal_cusp",
    "premolar": "buccal_cusp",
    "canine": "cusp_tip",
    "incisor": "incisal_tip",
}


def landmark_name(tooth, landmark):
    """Full landmark name: landmark_name('UR6', 'mesial') -> 'UR6_mesial'."""
    tooth_id = tooth if isinstance(tooth, ToothId) else ToothId.parse(tooth)
    if not re.match(r"^[a-z][a-z0-9_]*$", landmark):
        raise ValueError(f"Invalid landmark name {landmark!r}: use lowercase letters, "
                         "digits and underscores, e.g. 'mesial' or 'buccal_cusp'.")
    return f"{tooth_id.name}_{landmark}"


def split_landmark_name(full_name):
    """'UR6_mesial' -> (ToothId UR6, 'mesial').
    Returns None if the name is not in the UR6_mesial style (e.g. a
    mesh called 'UpperBase', or 'UR6_mesial.001' duplicated by Blender)."""
    m = _LANDMARK_RE.match(full_name)
    if not m:
        return None
    return ToothId.parse(m.group(1)), m.group(2)
