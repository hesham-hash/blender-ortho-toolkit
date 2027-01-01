# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The choices inside an analysis (OPTIONS in its file), for example which teeth
or which methods. No bpy.

What the user chose is a dict: {option name: value}, or {option name: (values)}
for an option with many=True. Every option is always in it.
"""


def first_choices(module):
    """The choices of a new file: nothing ticked, the first value of each list."""
    return {o.name: () if o.many else o.values[0][0] for o in module.OPTIONS}


def shown_options(module, choices):
    """The options that mean something with these choices."""
    return [o for o in module.OPTIONS if o.shown is None or o.shown(choices)]


def nothing_chosen(module, choices):
    """The label of an option in which the user still has to choose something,
    or "" when the analysis can be used."""
    for option in shown_options(module, choices):
        if option.many and not choices[option.name]:
            return option.label.split(" (")[0]
    return ""


def words(module, choices):
    """[(label, "words; words")] of the choices, for a panel or a report."""
    lines = []
    for option in shown_options(module, choices):
        chosen = choices[option.name] if option.many else (choices[option.name],)
        lines.append((option.label, "; ".join(text for value, text, _ in option.values
                                              if value in chosen) or "-"))
    return lines


def asked_by(module, choices, first):
    """{case point: [what it is for]}, for the points a model needs in the case
    file. That is the chosen values that ask for it (for example the methods),
    or the analysis itself when it needs the point whatever is chosen."""
    reasons = {name: [] for name in module.case_points(choices, first)}
    for option in module.OPTIONS:
        if option.many:
            always = module.case_points({**choices, option.name: ()}, first)
            for value, text, _ in option.values:
                if value in choices[option.name]:
                    for name in module.case_points({**choices, option.name: (value,)}, first):
                        if name not in always and name in reasons:
                            reasons[name].append(text)
    return {name: found or [module.LABEL] for name, found in reasons.items()}


def from_settings(module, given):
    """The choices from the lines of the settings file, e.g.
    {"methods": ["along_raphe"], "canine_point": "both"}. Raises ValueError
    with what is wrong."""
    many = [o.name for o in module.OPTIONS if o.many]
    if not isinstance(given, dict):
        example = f"{many[0]}: [...]" if many else f"{module.OPTIONS[0].name}: ..."
        raise ValueError(f"must have lines below it, such as  {example}")
    options = {o.name: o for o in module.OPTIONS}
    for name in given:
        if name not in options:
            raise ValueError(f"has an unknown line {name!r} (known: {', '.join(options)})")
    choices = first_choices(module)
    for name, option in options.items():
        known = [value for value, _, _ in option.values]
        if option.many:
            chosen = given.get(name)
            if not isinstance(chosen, list) or not chosen:
                raise ValueError(f"needs  {name}: [...]  with at least one of: {', '.join(known)}")
            for value in chosen:
                if value not in known:
                    raise ValueError(f"has an unknown value {value!r} in {name} "
                                     f"(known: {', '.join(known)})")
            choices[name] = tuple(value for value in known if value in chosen)
        elif name in given:
            if given[name] not in known:
                raise ValueError(f"{name} must be one of: {', '.join(known)}")
            choices[name] = given[name]
    return choices
