# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run every test of the toolkit with one command and print one summary.

    python scripts/run_tests.py                       (Linux and Windows)
    python scripts/run_tests.py --blender "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe"

What it runs:
  1. pytest on tests/            (core maths, no Blender)
  2. every tests/blender/test_*.py   inside Blender

Each Blender file runs in its own fresh Blender (blender -b --factory-startup),
exactly like the command at the top of each file.

Which Blender: --blender PATH, else the BLENDER environment variable, else
`blender` on the PATH, else the usual install folder (Windows/Linux).
With --bpy the Blender files run with this Python instead (needs the `bpy`
module from PyPI; that is how the tests are run on a server).

pytest needs `pytest`, `numpy` and `mathutils` in this Python. If they are
missing (mathutils has no Windows wheel), pytest is run inside Blender's own
Python instead, if pytest is installed there; otherwise that step is shown
as SKIPPED with the reason. Install pytest into Blender's Python with:
    "<blender folder>/5.0/python/bin/python" -m pip install pytest

Options:
  -k TEXT      run only the Blender files whose name contains TEXT
  --no-pytest  skip step 1         --no-blender  skip step 2
  -v           show the full output of every file (default: only failures)
  --strict     a SKIPPED step counts as a failure (used by scripts/release.py)

Exit code 0 = everything passed (skipped steps are listed but are not failures,
unless --strict).
A full log of the last run is written to tests/last_run.log.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(REPO, "tests")
LOG_PATH = os.path.join(TESTS, "last_run.log")

# Where Blender is usually installed (used only if nothing else is given).
USUAL_BLENDER_PATHS = [
    r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
    "/usr/bin/blender",
    "/usr/local/bin/blender",
    "/opt/blender/blender",
]

PASSED, FAILED, SKIPPED = "PASSED", "FAILED", "SKIPPED"


# ----------------------------------------------------------------- finding things
def find_blender(given):
    """Path to the Blender program, or None."""
    for candidate in (given, os.environ.get("BLENDER"), shutil.which("blender")):
        if candidate:
            return candidate
    for path in USUAL_BLENDER_PATHS:
        if os.path.isfile(path):
            return path
    return None


def python_has(python, modules):
    """True if `python` can import all `modules`."""
    code = "import " + ", ".join(modules)
    result = subprocess.run([python, "-c", code], capture_output=True)
    return result.returncode == 0


def blender_python_has_pytest(blender):
    code = "import sys\ntry:\n import pytest\nexcept ImportError:\n sys.exit(3)"
    result = subprocess.run(
        [blender, "-b", "--factory-startup", "--python-exit-code", "1",
         "--python-expr", code], capture_output=True)
    return result.returncode == 0


# ----------------------------------------------------------------- running
def run(command):
    """Run a command; returns (exit code, combined output, seconds)."""
    start = time.time()
    result = subprocess.run(command, cwd=REPO, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    return result.returncode, result.stdout, time.time() - start


def count_pytest(output):
    """(passed, failed) from pytest's last line, e.g.
    '68 passed, 1 failed, 1 error in 0.3s' -> (68, 2)."""
    lines = [line for line in output.splitlines() if line.strip()]
    last = lines[-1] if lines else ""

    def number(word):
        found = re.search(r"(\d+) " + word, last)
        return int(found.group(1)) if found else 0

    return number("passed"), number("failed") + number("error")


def count_harness(output):
    """(passed, failed) from the last line the Blender test files print,
    e.g. '4 passed, 0 failed'."""
    found = re.findall(r"^(\d+) passed, (\d+) failed", output, re.MULTILINE)
    if not found:
        return 0, 0
    return int(found[-1][0]), int(found[-1][1])


def pytest_step(blender, use_bpy):
    """Returns (label, command or None, skip reason)."""
    if python_has(sys.executable, ["pytest", "numpy", "mathutils"]):
        return "pytest", [sys.executable, "-m", "pytest", "-q", "tests"], ""
    if blender and not use_bpy and blender_python_has_pytest(blender):
        code = ("import sys, pytest; "
                "sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', 'tests']))")
        return ("pytest (in Blender's Python)",
                [blender, "-b", "--factory-startup", "--python-exit-code", "1",
                 "--python-expr", code], "")
    return ("pytest", None,
            "pytest/numpy/mathutils not found in this Python or in Blender's Python "
            "(see the top of this script for how to install pytest)")


def blender_files(pattern):
    files = sorted(glob.glob(os.path.join(TESTS, "blender", "test_*.py")))
    if pattern:
        files = [f for f in files if pattern in os.path.basename(f)]
    return files


def blender_command(path, blender, use_bpy):
    if use_bpy:
        return [sys.executable, path]
    return [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", path]


# ----------------------------------------------------------------- main
def main(argv=None):
    parser = argparse.ArgumentParser(description="Run all OrthoStudyModel tests.")
    parser.add_argument("--blender", help="path to the Blender program")
    parser.add_argument("--bpy", action="store_true",
                        help="run the Blender files with this Python's bpy module")
    parser.add_argument("-k", dest="pattern", default="",
                        help="only Blender files whose name contains this text")
    parser.add_argument("--no-pytest", action="store_true")
    parser.add_argument("--no-blender", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--strict", action="store_true",
                        help="count skipped steps as failures")
    args = parser.parse_args(argv)

    blender = None if args.bpy else find_blender(args.blender)
    rows = []          # (name, status, passed, failed, seconds, note)
    log = []

    def record(name, command, counter):
        code, output, seconds = run(command)
        passed, failed = counter(output)
        status = PASSED if code == 0 else FAILED
        if status == FAILED and failed == 0:
            failed = 1                # crashed before it could count
        rows.append((name, status, passed, failed, seconds, ""))
        log.append(f"===== {name} ({status}, exit code {code})\n{' '.join(command)}\n{output}")
        if args.verbose or status == FAILED:
            print(f"\n----- {name}: {status}\n{output.rstrip()}\n")
        else:
            print(f"  {status:7} {name}")

    print(f"OrthoStudyModel tests in {REPO}")
    print(f"Python : {sys.executable}")
    if args.bpy:
        print("Blender: bpy module of this Python")
    else:
        print(f"Blender: {blender or 'NOT FOUND (use --blender PATH)'}")
    print()

    if not args.no_pytest:
        label, command, reason = pytest_step(blender, args.bpy)
        if command is None:
            rows.append((label, SKIPPED, 0, 0, 0.0, reason))
            print(f"  {SKIPPED:7} {label}: {reason}")
        else:
            record(label, command, count_pytest)

    if not args.no_blender:
        if not args.bpy and blender is None:
            reason = "Blender not found (use --blender PATH or set BLENDER)"
            rows.append(("Blender tests", SKIPPED, 0, 0, 0.0, reason))
            print(f"  {SKIPPED:7} Blender tests: {reason}")
        else:
            for path in blender_files(args.pattern):
                name = os.path.relpath(path, REPO).replace(os.sep, "/")
                record(name, blender_command(path, blender, args.bpy), count_harness)

    # ---- summary
    total_passed = sum(r[2] for r in rows)
    total_failed = sum(r[3] for r in rows)
    failed_steps = [r for r in rows if r[1] == FAILED]
    skipped_steps = [r for r in rows if r[1] == SKIPPED]
    seconds = sum(r[4] for r in rows)

    lines = ["", "=" * 70, "SUMMARY"]
    for name, status, passed, failed, secs, note in rows:
        detail = note if status == SKIPPED else f"{passed} passed, {failed} failed, {secs:.1f} s"
        lines.append(f"  {status:7} {name:45} {detail}")
    lines.append("-" * 70)
    if failed_steps:
        verdict = f"{len(failed_steps)} FILE(S) FAILED"
    elif skipped_steps and args.strict:
        verdict = "INCOMPLETE (--strict: skipped steps count as failures)"
    else:
        verdict = "ALL PASSED"
    lines.append(f"{verdict}: {total_passed} tests passed, {total_failed} failed, "
                 f"{len(skipped_steps)} step(s) skipped, {seconds:.0f} s")
    lines.append(f"Full log: {LOG_PATH}")
    print("\n".join(lines))

    with open(LOG_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(log + lines) + "\n")

    return 1 if failed_steps or (args.strict and skipped_steps) else 0


if __name__ == "__main__":
    sys.exit(main())
