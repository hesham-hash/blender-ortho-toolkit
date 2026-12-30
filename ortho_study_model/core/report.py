# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writing results to a YAML file. No bpy.

Moved unchanged from the old measurements.py (export_measurements).
"""
import os

import yaml


def write_yaml(data, filepath):
    """Write `data` to `filepath`, creating the folder if needed.
    Keys keep their order (sort_keys=False)."""
    directory = os.path.dirname(filepath)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)

    with open(filepath, "w") as f:
        yaml.dump(data, f, sort_keys=False, default_flow_style=False)
