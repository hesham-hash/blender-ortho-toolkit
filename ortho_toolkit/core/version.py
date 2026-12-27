# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The toolkit's version, read from blender_manifest.toml (the one place
where it is written). No bpy."""
import os
import tomllib

MANIFEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "blender_manifest.toml")


def toolkit_version():
    """e.g. "0.6.0", or "unknown" if the manifest can't be read."""
    try:
        with open(MANIFEST, "rb") as f:
            return tomllib.load(f).get("version", "unknown")
    except (OSError, tomllib.TOMLDecodeError):
        return "unknown"
