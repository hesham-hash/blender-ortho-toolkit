# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The measurements of a canine retraction study between two models: how far the
upper canines went back, turned and tipped, how much the first molars came
forward (anchorage loss), and how much of the extraction space is closed. No bpy.

MEASUREMENTS below is the list. Most are against a reference in the palate, and
the user chooses whose (WAYS): that of the first model for every timepoint, or
that of each model. To add one: write its function, add it to MEASUREMENTS, add a
test with a known answer (tests/known_movement.py) and its source in docs/methods.md.

The reference is the mid-palatal raphe seen from occlusal: the line raphe.posterior
-> raphe.anterior, flattened onto the occlusal plane of the model it was placed on
(raphe_frame()), and the rugae line: at right angles to it, through the midpoint
of the medial ends of the two third rugae.

Signs, the same on the right and the left side:
  canine distal movement, molar mesial movement, space closure    + = the distance got smaller
  rotation change  + = mesial-in      (as in measures/tooth_angles.py)
  tipping change   + = crown tipped mesially     (the same)

Values are not rounded here; rounding happens only in the report.
"""
import math
from dataclasses import dataclass

from .geometry import Frame

SIDES = {"right": "UR", "left": "UL"}
RAPHE = ("raphe.anterior", "raphe.posterior")
RUGAE = ("rugae.third.right.medial", "rugae.third.left.medial")

SUPERIMPOSED, EACH_MODEL = "superimposed", "each_model"
WAYS = {SUPERIMPOSED: "Superimposed", EACH_MODEL: "Each model alone"}


@dataclass(frozen=True)
class Stage:
    """One model as the methods need it."""
    label: str                      # "T0"
    model: object                   # StudyModel, after the superimposition
    occlusal: Frame                 # the axes of its own aligned file: z = occlusal plane normal
    superimposed_on: str = ""       # label of the model it was superimposed on

    def tooth_point(self, tooth, landmark):
        try:
            return self.model.tooth(tooth).landmark(landmark)
        except LookupError:
            raise LookupError(f"{tooth}_{landmark} is missing in {self.label}") from None

    def point(self, name):
        if name not in self.model.points:
            raise LookupError(f"{name} is missing in {self.label}")
        return self.model.points[name].copy()


def raphe_frame(stage):
    """Axes of the palate: y = the raphe seen from occlusal (+ anterior),
    z = normal of the occlusal plane, x = the patient's right."""
    front, back = (stage.point(name) for name in RAPHE)
    z = stage.occlusal.z
    y = front - back
    y = y - y.dot(z) * z
    if y.length < 1.0:
        raise ValueError(f"the two raphe points of {stage.label} are less than 1 mm apart")
    y.normalize()
    if y.dot(stage.occlusal.y) <= 0:
        raise ValueError(f"raphe.anterior is not in front of raphe.posterior in {stage.label}")
    return Frame(back, y.cross(z).normalized(), y, z)


def rugae_middle(stage):
    """The midpoint of the medial ends of the third rugae: the rugae line goes through it."""
    right, left = (stage.point(name) for name in RUGAE)
    return (right + left) / 2


def change(first, later):
    """later - first for angles, kept within -180..180."""
    return (later - first + 180.0) % 360.0 - 180.0


# ----------------------------------------------------------------- the measurements
# Each takes (Stage, the Stage whose palate is the reference, "UR" or "UL") and
# gives the value at that Stage.
def in_front_of_rugae(stage, reference, name):
    """Distance at right angles to the rugae line. Negative = behind it."""
    return (stage.tooth_point(name[:3], name[4:]) - rugae_middle(reference)).dot(raphe_frame(reference).y)


def canine_to_rugae(stage, reference, side):
    return in_front_of_rugae(stage, reference, f"{side}3_cusp_tip")


def molar_to_rugae(stage, reference, side):
    return -in_front_of_rugae(stage, reference, f"{side}6_mesial")


def seen_along(stage, tooth, back, front, up):
    """The direction from the point `back` to the point `front` of a tooth, seen along `up`."""
    line = stage.tooth_point(tooth, front) - stage.tooth_point(tooth, back)
    line = line - line.dot(up) * up
    if line.length < 1e-6:
        raise ValueError(f"the {back} and {front} points of {tooth} are the same in {stage.label}")
    return line.normalized()


# The line whose angle with the raphe is the rotation: from its back to its front end.
TOOTH_LINES = {"3": ("distal", "mesial"), "6": ("distobuccal_cusp", "mesiolingual_cusp")}


def tooth_line(stage, tooth, up):
    return seen_along(stage, tooth, *TOOTH_LINES[tooth[2]], up)


def _rotation(stage, reference, tooth):
    """Angle between the raphe and the line of the tooth, seen from occlusal.
    + = its front end turned toward the midline."""
    axes = raphe_frame(reference)
    line = tooth_line(stage, tooth, axes.z)
    toward_midline = -line.dot(axes.x) if tooth[1] == "R" else line.dot(axes.x)
    return math.degrees(math.atan2(toward_midline, line.dot(axes.y)))


def canine_rotation(stage, reference, side):
    return _rotation(stage, reference, side + "3")


def molar_rotation(stage, reference, side):
    return _rotation(stage, reference, side + "6")


def tipping_directions(stage, reference, side):
    """(mesial, up): the two directions in which the tipping of a canine is seen.
    up = at right angles to the occlusal plane of the reference. mesial = along the
    mesiodistal line of the canine on this model, so a canine that is only rotated
    does not look tipped."""
    up = reference.occlusal.z
    return tooth_line(stage, side + "3", up), up


def canine_tipping(stage, reference, side):
    tooth = side + "3"
    mesial, up = tipping_directions(stage, reference, side)
    crown = stage.tooth_point(tooth, "cusp_tip") - stage.tooth_point(tooth, "cervical_midpoint")
    forward, down = crown.dot(mesial), -crown.dot(up)
    if math.hypot(forward, down) < 1e-6:
        raise ValueError(f"the crown axis of {tooth} can't be seen from the side in {stage.label}")
    return math.degrees(math.atan2(forward, down))


def canine_straight_line(stage, reference, side):
    return (stage.tooth_point(side + "3", "cusp_tip") - reference.tooth_point(side + "3", "cusp_tip")).length


def extraction_space(stage, reference, side):
    return (stage.tooth_point(side + "5", "mesial") - stage.tooth_point(side + "3", "distal")).length


@dataclass(frozen=True)
class Measurement:
    label: str
    unit: str                        # "mm" or "degrees"
    definition: str                  # {model} = "the first model" or "the same model"
    source: str
    value: object                    # one of the functions above
    tooth: str                       # "3", "6" or "" (between two teeth)
    points: tuple                    # the tooth points it needs
    changed: str                     # the name of its change in the tables
    ways: tuple = (SUPERIMPOSED, EACH_MODEL)    # () = no reference: the same number in both
    gets_smaller: bool = True        # the change is first - later; False: later - first
    only_change: bool = False        # its value at one timepoint means nothing


NAHIDH = "Nahidh and Yassir 2023 (review)"
ZIEGLER = "Ziegler and Ingervall 1989"
HOGGAN = "Hoggan and Sadowsky 2001"
YOUNES = "Younes 2025"
VIGANO = "Vigan\u00f3 2016"
TOOLKIT = "Defined for this toolkit"

MEASUREMENTS = {
    "canine_to_rugae": Measurement(
        "Canine to rugae line", "mm",
        "Distance from the canine cusp tip to the rugae line of {model}, at right angles to the "
        "line and seen from occlusal; negative behind the line. Distal movement = first - later, + = distal",
        f"{NAHIDH}; {HOGGAN}", canine_to_rugae, "3", ("3_cusp_tip",), "canine_distal_movement"),
    "canine_rotation": Measurement(
        "Canine rotation", "degrees",
        "Angle between the line through the mesial and distal points of the canine and the raphe of "
        "{model}, seen from occlusal. Change = later - first, + = mesial-in",
        f"{ZIEGLER}; {YOUNES}", canine_rotation, "3", ("3_mesial", "3_distal"), "canine_rotation_change",
        gets_smaller=False),
    "canine_tipping": Measurement(
        "Canine crown tipping", "degrees",
        "Angle of the crown axis (cervical midpoint to cusp tip) against the perpendicular to the "
        "occlusal plane of {model}, seen at right angles to the mesiodistal line of the canine. It is "
        "the crown only, not the root. Change = later - first, + = crown tipped mesially",
        TOOLKIT, canine_tipping, "3", ("3_cusp_tip", "3_cervical_midpoint", "3_mesial", "3_distal"),
        "canine_tipping_change", (SUPERIMPOSED,), gets_smaller=False),
    "canine_straight_line": Measurement(
        "Canine straight line movement", "mm",
        "Shortest distance between the canine cusp tip on the two superimposed models. It has no "
        "direction, so no sign",
        YOUNES, canine_straight_line, "3", ("3_cusp_tip",), "canine_straight_line_movement",
        (SUPERIMPOSED,), gets_smaller=False, only_change=True),
    "molar_to_rugae": Measurement(
        "Anchorage loss: first molar to rugae line", "mm",
        "Distance from the mesial contact point of the first molar to the rugae line of {model}, at "
        "right angles to the line and seen from occlusal. Mesial movement = first - later, "
        "+ = the molar came forward",
        HOGGAN, molar_to_rugae, "6", ("6_mesial",), "molar_mesial_movement"),
    "molar_rotation": Measurement(
        "Anchorage loss: first molar rotation", "degrees",
        "Angle between the line through the mesiopalatal and distobuccal cusp tips of the first molar "
        "and the raphe of {model}, seen from occlusal. Change = later - first, + = mesial-in",
        VIGANO, molar_rotation, "6", ("6_mesiolingual_cusp", "6_distobuccal_cusp"), "molar_rotation_change",
        gets_smaller=False),
    "extraction_space": Measurement(
        "Extraction space", "mm",
        "Distance from the distal point of the canine to the mesial point of the second premolar, on "
        "the model itself, so it needs no reference. Closure = first - later",
        TOOLKIT, extraction_space, "", ("3_distal", "5_mesial"), "extraction_space_closure", ()),
}


@dataclass(frozen=True)
class Number:
    """One measurement in one way: a line of the report."""
    measurement: Measurement
    way: str                         # SUPERIMPOSED, EACH_MODEL or "" (no reference)
    name: str                        # its value at a timepoint, in the tables
    changed: str                     # its change, in the tables

    @property
    def label(self):
        m = self.measurement
        return f"{m.label}, {WAYS[self.way].lower()}" if self.way else m.label

    @property
    def definition(self):
        model = "the first model" if self.way == SUPERIMPOSED else "the same model"
        return self.measurement.definition.format(model=model)

    def value(self, first, stage, side):
        """Its value at a stage."""
        return self.measurement.value(stage, first if self.way == SUPERIMPOSED else stage, side)

    def change(self, a, b):
        m = self.measurement
        return a - b if m.gets_smaller else change(a, b) if m.unit == "degrees" else b - a


def _numbers():
    found = []
    for name, m in MEASUREMENTS.items():
        for way in m.ways or ("",):
            # the way is in the name only where there are two: they give different numbers
            end = f"_{way}" if len(m.ways) > 1 else ""
            found.append(Number(m, way, name + end, m.changed + end))
    return {number.name: number for number in found}


NUMBERS = _numbers()


def numbers_of(ways):
    """The Numbers that the chosen ways give."""
    return [n for n in NUMBERS.values() if (n.way in ways if n.way else ways)]


# ----------------------------------------------------------------- points
def points_needed(ways, first_model=True):
    """Names of the landmarks needed on the first model, or on a later one."""
    names = [*RAPHE, *RUGAE] if EACH_MODEL in ways or (ways and first_model) else []
    wanted = {point for number in numbers_of(ways) for point in number.measurement.points}
    return names + [side + point for side in SIDES.values() for point in TOOTH_POINTS if point in wanted]


# In the order to place them.
TOOTH_POINTS = tuple(dict.fromkeys(point for m in MEASUREMENTS.values() for point in m.points))


# ----------------------------------------------------------------- the report
def measure(first, later, ways):
    """What the chosen ways measure between two Stages. Returns (values, problems):

    values    {name of the Number: {"right": {"first", "later", "change"}, "left": ...}}
    problems  what could not be measured, and why. It has no value then."""
    values, problems = {}, []
    pair = f"{first.label}->{later.label}"
    apart = later.superimposed_on != first.label
    if apart and SUPERIMPOSED in ways:
        problems.append(f"{pair} {WAYS[SUPERIMPOSED]}: {later.label} is not superimposed on {first.label}")
    for number in numbers_of(ways):
        if apart and number.way == SUPERIMPOSED:
            continue
        for side, teeth in SIDES.items():
            try:
                a, b = (number.value(first, stage, teeth) for stage in (first, later))
            except (LookupError, ValueError) as e:
                problems.append(f"{pair} {number.label}, {side}: {str(e).strip(chr(39))}")
                continue
            values.setdefault(number.name, {})[side] = {
                "first": a, "later": b, "change": number.change(a, b)}
    return values, problems


def definitions(ways):
    """{name: its label, unit, definition and source}, for the report."""
    return {n.name: {"name": n.label, "unit": n.measurement.unit, "definition": n.definition,
                     "source": n.measurement.source} for n in numbers_of(ways)}
