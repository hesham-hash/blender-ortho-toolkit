# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""How far the upper canines moved between two models, by several published
methods. The user chooses the methods; none is the "right" one, and they do
not give the same number. No bpy.

METHODS at the end of this file is the list of all methods. To add one: write
its function, add it to METHODS, add a test with a known answer
(tests/test_canine_movement.py) and its source in docs/methods.md.

Directions. Every method that needs a direction uses the mid-palatal raphe
seen from occlusal: the line raphe.posterior -> raphe.anterior, flattened onto
the occlusal plane of the model it was placed on (raphe_frame()).

Signs, the same on the right and the left side:
  distal movement  + = distal
  rotation change  + = mesial-in      (as in measures/tooth_angles.py)
  tipping change   + = crown tipped mesially     (the same)

Values are not rounded here; rounding happens only in the report.
"""
import math
from dataclasses import dataclass

from .geometry import Frame

CANINES = ("UR3", "UL3")
RAPHE = ("raphe.anterior", "raphe.posterior")
RUGA = "rugae.third.{side}.medial"

# The choices inside the methods: name -> {value: the words shown for it}.
OPTIONS = {
    "canine_point": {
        "cusp_tip": "Cusp tip",
        "cervical_midpoint": "Cervical midpoint",
        "both": "Both",
    },
    "rugae_line": {
        "same_side": "Ruga of the same side",
        "midpoint": "Midpoint of both rugae",
    },
    "rotation_points": {
        "contact_points": "Contact points",
        "marginal_ridges": "Marginal ridges",
    },
}
ROTATION_LANDMARKS = {
    "contact_points": ("mesial", "distal"),
    "marginal_ridges": ("mesial_marginal_ridge", "distal_marginal_ridge"),
}


@dataclass(frozen=True)
class Choice:
    """What the user chose: the methods, and the options inside them."""
    methods: tuple = ()
    canine_point: str = "cusp_tip"
    rugae_line: str = "same_side"
    rotation_points: str = "contact_points"

    def canine_points(self):
        both = ("cusp_tip", "cervical_midpoint")
        return both if self.canine_point == "both" else (self.canine_point,)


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


def change(first, later):
    """later - first for angles, kept within -180..180."""
    return (later - first + 180.0) % 360.0 - 180.0


# ----------------------------------------------------------------- the methods
# Each takes (first Stage, later Stage, tooth, Choice, name of the canine point)
# and returns {name: value}. The point is None for the methods without that choice.
def along_raphe(first, later, tooth, choice, point):
    axes = raphe_frame(first)
    moved = later.tooth_point(tooth, point) - first.tooth_point(tooth, point)
    return {"distal_movement": -moved.dot(axes.y)}


def rugae_line(first, later, tooth, choice, point):
    def in_front_of_line(stage):
        axes = raphe_frame(stage)
        if choice.rugae_line == "midpoint":
            line = (stage.point(RUGA.format(side="right")) + stage.point(RUGA.format(side="left"))) / 2
        else:
            line = stage.point(RUGA.format(side="right" if tooth[1] == "R" else "left"))
        return (stage.tooth_point(tooth, point) - line).dot(axes.y)

    a, b = in_front_of_line(first), in_front_of_line(later)
    return {"first": a, "later": b, "distal_movement": a - b}


def straight_line(first, later, tooth, choice, point):
    return {"distance": (later.tooth_point(tooth, point) - first.tooth_point(tooth, point)).length}


def canine_to_molar(first, later, tooth, choice, point):
    a, b = ((stage.tooth_point(tooth, "cusp_tip")
             - stage.tooth_point(tooth[:2] + "6", "mesiobuccal_cusp")).length
            for stage in (first, later))
    return {"first": a, "later": b, "shortening": a - b}


def _rotation(stage, axes, tooth, choice):
    """Angle between the raphe and the distal -> mesial line, seen from
    occlusal. + = the mesial end turned toward the midline."""
    mesial, distal = (stage.tooth_point(tooth, name)
                      for name in ROTATION_LANDMARKS[choice.rotation_points])
    line = mesial - distal
    toward_midline = -line.dot(axes.x) if tooth[1] == "R" else line.dot(axes.x)
    forward = line.dot(axes.y)
    if math.hypot(toward_midline, forward) < 1e-6:
        raise ValueError(f"the mesial and distal points of {tooth} are the same in {stage.label}")
    return math.degrees(math.atan2(toward_midline, forward))


def rotation(first, later, tooth, choice, point):
    axes = raphe_frame(first)
    a, b = (_rotation(stage, axes, tooth, choice) for stage in (first, later))
    return {"first": a, "later": b, "change": change(a, b)}


def rotation_own_raphe(first, later, tooth, choice, point):
    a, b = (_rotation(stage, raphe_frame(stage), tooth, choice) for stage in (first, later))
    return {"first": a, "later": b, "change": change(a, b)}


def tipping(first, later, tooth, choice, point):
    axes = raphe_frame(first)

    def angle(stage):
        crown = stage.tooth_point(tooth, "cusp_tip") - stage.tooth_point(tooth, "cervical_midpoint")
        forward, down = crown.dot(axes.y), -crown.dot(axes.z)
        if math.hypot(forward, down) < 1e-6:
            raise ValueError(f"the crown axis of {tooth} can't be seen from the side in {stage.label}")
        return math.degrees(math.atan2(forward, down))

    a, b = angle(first), angle(later)
    return {"first": a, "later": b, "change": change(a, b)}


@dataclass(frozen=True)
class Method:
    label: str
    unit: str
    definition: str
    source: str
    measure: object                  # one of the functions above
    superimposed: bool               # needs the later model superimposed on the first
    options: tuple = ()              # which OPTIONS it uses
    raphe: str = ""                  # raphe points on: "first" model, "every" model, "" = none


YOUNES = "Younes 2025"
NAHIDH = "Nahidh and Yassir 2023 (review)"
ZIEGLER = "Ziegler and Ingervall 1989"
HOGGAN = "Hoggan and Sadowsky 2001"

METHODS = {
    "along_raphe": Method(
        "Along the raphe, superimposed", "mm",
        "Movement of the canine point along the mid-palatal raphe of the first model, "
        "seen from occlusal. + = distal",
        NAHIDH, along_raphe, True, ("canine_point",), "first"),
    "rugae_line": Method(
        "Rugae line on each model", "mm",
        "Distance along the raphe from the medial end of the third ruga to the canine point, "
        "each model with its own raphe and rugae. Distal movement = first - later. "
        "+ = the point is in front of the ruga, and distal movement",
        f"{NAHIDH}; {HOGGAN}", rugae_line, False, ("canine_point", "rugae_line"), "every"),
    "straight_line": Method(
        "Straight line, superimposed", "mm",
        "Shortest distance between the canine point on the two superimposed models. "
        "It has no direction, so no sign",
        YOUNES, straight_line, True, ("canine_point",)),
    "canine_to_molar": Method(
        "Canine to first molar", "mm",
        "Shortening of the distance from the canine cusp tip to the mesiobuccal cusp tip of the "
        "first molar on its side. It also contains the movement of the molar",
        NAHIDH, canine_to_molar, False),
    "rotation": Method(
        "Rotation, superimposed", "degrees",
        "Angle between the mesiodistal line of the canine and the raphe of the first model, seen "
        "from occlusal. Change = later - first, + = mesial-in",
        f"{ZIEGLER}; {YOUNES}", rotation, True, ("rotation_points",), "first"),
    "rotation_own_raphe": Method(
        "Rotation, own raphe on each model", "degrees",
        "Angle between the mesiodistal line of the canine and the raphe of the same model, seen "
        "from occlusal. Change = later - first, + = mesial-in",
        f"{ZIEGLER}; {YOUNES}", rotation_own_raphe, False, ("rotation_points",), "every"),
    "tipping": Method(
        "Crown tipping, superimposed", "degrees",
        "Angle of the crown axis (cervical midpoint to cusp tip) against the perpendicular to the "
        "occlusal plane of the first model, seen from the side along its raphe. It is the crown "
        "only, not the root. Change = later - first, + = crown tipped mesially",
        "Defined for this toolkit", tipping, True, (), "first"),
}


# ----------------------------------------------------------------- points
def points_needed(choice, first_model=True):
    """Names of the landmarks the chosen methods need on the first model, or
    on a later one, in the order to place them."""
    names = []
    methods = [METHODS[name] for name in METHODS if name in choice.methods]
    if any(m.raphe == "every" or (m.raphe and first_model) for m in methods):
        names += RAPHE
    if "rugae_line" in choice.methods:
        names += [RUGA.format(side="right"), RUGA.format(side="left")]
    landmarks = []
    if any("canine_point" in m.options for m in methods):
        landmarks += choice.canine_points()
    if "canine_to_molar" in choice.methods:
        landmarks.append("cusp_tip")
    if "tipping" in choice.methods:
        landmarks += ["cusp_tip", "cervical_midpoint"]
    if any("rotation_points" in m.options for m in methods):
        landmarks += ROTATION_LANDMARKS[choice.rotation_points]
    for tooth in CANINES:
        names += [f"{tooth}_{landmark}" for landmark in dict.fromkeys(landmarks)]
        if "canine_to_molar" in choice.methods:
            names.append(f"{tooth[:2]}6_mesiobuccal_cusp")
    return names


# ----------------------------------------------------------------- the report
def measure(first, later, choice):
    """The chosen methods for one pair of Stages. Returns (values, problems):

    values    {method: {"UR3": {...}, "UL3": {...}}}. Methods with a choice of
              canine point have one more level: {"UR3": {"cusp_tip": {...}}}
    problems  what could not be measured, and why. It has no value then."""
    values, problems = {}, []
    pair = f"{first.label}->{later.label}"
    for name, method in METHODS.items():
        if name not in choice.methods:
            continue
        if method.superimposed and later.superimposed_on != first.label:
            problems.append(f"{pair} {name}: {later.label} is not superimposed on {first.label}")
            continue
        by_point = "canine_point" in method.options
        result = {}
        for tooth in CANINES:
            for point in choice.canine_points() if by_point else (None,):
                try:
                    value = method.measure(first, later, tooth, choice, point)
                except (LookupError, ValueError) as e:
                    problems.append(f"{pair} {name} {tooth}: {str(e).strip(chr(39))}")
                    continue
                if by_point:
                    result.setdefault(tooth, {})[point] = value
                else:
                    result[tooth] = value
        if result:
            values[name] = result
    return values, problems


def report(stages, choice):
    """The canine movement part of the report: from the first of `stages` to
    every later one, by every chosen method, with what each method means."""
    methods = {}
    for name, method in METHODS.items():
        if name not in choice.methods:
            continue
        methods[name] = {"name": method.label, "unit": method.unit,
                         "definition": method.definition, "source": method.source}
        for option in method.options:
            methods[name][option] = getattr(choice, option)
    data, problems = {"methods": methods}, []
    for later in stages[1:]:
        values, missing = measure(stages[0], later, choice)
        data[f"{stages[0].label}->{later.label}"] = values
        problems += missing
    data["not_measured"] = list(dict.fromkeys(problems))
    return data


# ----------------------------------------------------------------- the settings file
def choice_from_settings(value):
    """Choice from the canine_movement lines of the settings file, e.g.
    {"methods": ["along_raphe"], "canine_point": "both"}. Raises ValueError
    with what is wrong."""
    if not isinstance(value, dict):
        raise ValueError("must have lines below it, such as  methods: [along_raphe]")
    known = ["methods", *OPTIONS]
    for key in value:
        if key not in known:
            raise ValueError(f"has an unknown line {key!r} (known: {', '.join(known)})")
    names = value.get("methods")
    if not isinstance(names, list) or not names:
        raise ValueError("needs  methods: [...]  with at least one method")
    for name in names:
        if name not in METHODS:
            raise ValueError(f"has an unknown method {name!r} (known: {', '.join(METHODS)})")
    options = {key: value[key] for key in OPTIONS if key in value}
    for key, chosen in options.items():
        if chosen not in OPTIONS[key]:
            raise ValueError(f"{key} must be one of: {', '.join(OPTIONS[key])}")
    return Choice(tuple(names), **options)
