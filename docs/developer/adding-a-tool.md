# How to add a tool

The package has three layers. Keep each new tool in the same shape; the existing tools
are the examples (Align is the simplest complete one).

    ortho_study_model/
      core/      maths only, NO bpy: can be tested with pytest without Blender
      blender/   small bpy helpers shared by tools (scene reading, log, preferences, ui order)
      tools/     one module per tool: settings, operators, panel; calls core/
      __init__.py   TOOL_MODULES: the list of tools that are registered
      blender_manifest.toml   id, version, Blender version, bundled wheels

## Steps

1. **The maths in `core/<name>.py`.** Plain functions that take numbers or `mathutils.Vector`
   and return numbers. No `import bpy`. If it needs landmark positions, take a `source`
   object with `source.location(name)` (raises `KeyError` if missing), like
   `core/measurements.py`, so the tests can pass a dict instead of a scene.

2. **A pytest file `tests/test_<name>.py`** with a few hand-calculated examples
   (known input, known output, e.g. a 3-4-5 triangle). Import as `from core.<name> import ...`
   (`tests/conftest.py` puts `ortho_study_model/` on the path).

3. **The tool in `tools/<name>.py`**:
   - settings: a `PropertyGroup` or `Scene` properties;
   - operator(s): read the scene with `blender/scene.py` (`get_world_location(name)`:
     world coordinates, always current), call `core/`, write the result;
   - put `@logged` above `execute()` and use `report(self, {'ERROR'}, "...")` instead of
     `self.report(...)`, both from `blender/log.py`, so messages also reach the log file;
   - panel: `bl_category = TAB["<name>"]` and `bl_order = ORDER["<name>"]` from `blender/ui.py`
     (add your tool to `TAB` (which sidebar tab) and to `ORDER` where it belongs in the
     workflow; keep TOOL_MODULES in the same order), or a sub-panel of an
     existing one with `bl_parent_id`;
   - `register()` and `unregister()` (unregister in reverse order, delete the properties).
   Use relative imports (`from ..core.<name> import ...`).

4. **Register it**: import the module in `ortho_study_model/__init__.py` and add it to
   `TOOL_MODULES`.

5. **A Blender test `tests/blender/test_<name>.py`**: build a small scene with the helpers in
   `tests/blender_scenes.py`, run the operator with `bpy.ops...`, check the result.
   Copy the header of an existing one; end the file with `run_tests(globals())`.

6. **Run everything**: `python scripts/run_tests.py` (see
   [Tests and releases](testing-and-release.md)).

7. **Write it down**: an entry in `CHANGELOG.md` under the version "(in progress)", and a
   page in `docs/` for users. One git commit per tool or fix.

## Rules that keep the numbers trustworthy

- Never change how an existing measurement is calculated without a decision and a
  CHANGELOG entry that says the size of the change (before/after).
- Read landmark positions in world coordinates (`get_world_location`), never `.location`.
- Round only when writing a report, never inside a calculation.
- Keep operator names (`bl_idname`) and property names once released: old .blend files
  and keymaps depend on them.
- New report fields go after the existing ones; existing keys keep their names.
- If a file needs a Python package Blender does not ship, add its wheels (Linux x64 and
  Windows x64, cp311) to `wheels/` and to `wheels = [...]` in the manifest.
