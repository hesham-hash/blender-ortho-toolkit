# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a release: test, bump the version, update CHANGELOG.md and
CITATION.cff, commit and tag, and build the two zip files. Linux and Windows.

    python scripts/release.py 0.7.0 --blender "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe"
    python scripts/release.py 0.7.0 --dry-run        (only checks and tests, changes nothing)

Steps, in this order (it stops at the first problem):
  1. checks: the version looks like 1.2.3 and is higher than the current one;
     git has no uncommitted changes; no blank, [[...]], is left to fill in
  2. runs every test (scripts/run_tests.py --strict: a skipped step stops the
     release too, so a release is always fully tested)
  3. writes the version into ortho_study_model/blender_manifest.toml
  4. CHANGELOG.md: the "## vX.Y.Z (in progress)" heading becomes
     "## vX.Y.Z (date)"; if there is no such section, one is added for you to fill in.
     CITATION.cff gets the version and the date
  5. builds dist/vX.Y.Z/ortho_study_model_install.zip (install this in Blender; with LICENSE
     and THIRD_PARTY.md inside) and, if a
     Blender program was found, checks it with `blender --command extension validate`
     (if that fails, steps 3 and 4 are undone and the release stops)
  6. git commit "Release vX.Y.Z" and git tag vX.Y.Z
  7. builds dist/vX.Y.Z/ortho_study_model_full_with_tests.zip (whole repo with the tests,
     without the git history)

Options:
  --blender PATH / --bpy   which Blender runs the tests (as in run_tests.py)
  --skip-tests             skip step 2 (not recommended)
  --allow-skipped          let step 2 pass when a step was SKIPPED (e.g. no pytest on Windows)
  --no-git                 skip the clean-tree check and step 5
  --dry-run                steps 1 and 2 only

Nothing is uploaded anywhere. Old builds stay in dist/<old version>/.
"""
import argparse
import datetime
import fnmatch
import os
import re
import subprocess
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(REPO, "ortho_study_model")
MANIFEST = os.path.join(PACKAGE, "blender_manifest.toml")
CHANGELOG = os.path.join(REPO, "CHANGELOG.md")
CITATION = os.path.join(REPO, "CITATION.cff")
DIST = os.path.join(REPO, "dist")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_tests  # noqa: E402  (scripts/run_tests.py)

# Never put these in a zip.
ALWAYS_EXCLUDE = ["__pycache__", "*.pyc", ".pytest_cache", "last_run.log", "dist", "*.zip",
                  ".git"]
# Also put in the install zip: the GPL asks for its text next to the program.
LICENCE_FILES = ["LICENSE", "THIRD_PARTY.md"]
# A place in the files that still has to be filled in, e.g. the author's name.
BLANK = re.compile(r"\[\[[A-Z][A-Z_]*(: [^\]]*)?\]\]")
VERSION_LINE = re.compile(r'^version = "([^"]+)"', re.MULTILINE)


class ReleaseError(Exception):
    pass


# ----------------------------------------------------------------- small steps
def parse_version(text):
    if not re.fullmatch(r"\d+\.\d+\.\d+", text):
        raise ReleaseError(f"Version must look like 1.2.3, not {text!r}")
    return tuple(int(n) for n in text.split("."))


def current_version():
    with open(MANIFEST, encoding="utf-8") as f:
        found = VERSION_LINE.search(f.read())
    if not found:
        raise ReleaseError("No version line in blender_manifest.toml")
    return found.group(1)


def git(*args, check=True):
    result = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)} failed:\n{result.stderr}")
    return result.stdout


def check_clean_tree():
    changes = git("status", "--porcelain").strip()
    if changes:
        raise ReleaseError("Commit or stash these changes first:\n" + changes)


def files_with_blanks():
    """Files of the repo that still have a blank, [[...]], to fill in."""
    found = []
    for name in git("ls-files").splitlines():
        try:
            with open(os.path.join(REPO, name), encoding="utf-8") as f:
                if BLANK.search(f.read()):
                    found.append(name)
        except (UnicodeDecodeError, FileNotFoundError):
            continue                      # a wheel, or a file deleted just now
    return found


def check_no_blanks():
    found = files_with_blanks()
    if found:
        raise ReleaseError(f"{len(found)} file(s) still have a blank, [[...]], to fill in, e.g. "
                           + ", ".join(found[:5]))


def set_manifest_version(version):
    with open(MANIFEST, encoding="utf-8") as f:
        text = f.read()
    text = VERSION_LINE.sub(f'version = "{version}"', text, count=1)
    with open(MANIFEST, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def set_citation(version, today):
    """The version and the date in CITATION.cff (what GitHub and Zenodo show)."""
    with open(CITATION, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"^version: .*$", f"version: {version}", text, count=1, flags=re.MULTILINE)
    text = re.sub(r"^date-released: .*$", f"date-released: {today}", text, count=1,
                  flags=re.MULTILINE)
    with open(CITATION, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def update_changelog(version, today):
    """Date the version's "(in progress)" section, or add an empty one.
    Returns True if a section was dated, False if an empty one was added."""
    with open(CHANGELOG, encoding="utf-8") as f:
        text = f.read()
    heading = re.compile(rf"^## v{re.escape(version)} \(in progress\)[ \t]*$", re.MULTILINE)
    if heading.search(text):
        text = heading.sub(f"## v{version} ({today})", text, count=1)
        dated = True
    else:
        first = re.search(r"^## ", text, re.MULTILINE)
        stub = f"## v{version} ({today})\n\n- (describe the changes of this version)\n\n"
        at = first.start() if first else len(text)
        text = text[:at] + stub + text[at:]
        dated = False
    with open(CHANGELOG, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return dated


def manifest_excludes():
    """paths_exclude_pattern of the manifest's [build] section."""
    with open(MANIFEST, encoding="utf-8") as f:
        text = f.read()
    block = re.search(r"paths_exclude_pattern\s*=\s*\[(.*?)\]", text, re.DOTALL)
    return re.findall(r'"([^"]+)"', block.group(1)) if block else []


def excluded(relative_path, patterns):
    parts = relative_path.replace(os.sep, "/").split("/")
    for pattern in patterns:
        pattern = pattern.rstrip("/")
        if any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True
    return False


def zip_folder(folder, zip_path, prefix, patterns, extra=()):
    """Zip `folder`; names inside the zip start with `prefix` ("" = top level).
    `extra`: more files to put at the top of the zip. Returns the number of files."""
    count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(folder):
            rel_root = os.path.relpath(root, folder)
            dirs[:] = sorted(d for d in dirs
                             if not excluded(os.path.join(rel_root, d), patterns))
            for name in sorted(files):
                rel = os.path.normpath(os.path.join(rel_root, name))
                if excluded(rel, patterns):
                    continue
                z.write(os.path.join(root, name), prefix + rel.replace(os.sep, "/"))
                count += 1
        for path in extra:
            z.write(path, prefix + os.path.basename(path))
            count += 1
    return count


def validate_with_blender(blender, zip_path):
    result = subprocess.run([blender, "--command", "extension", "validate", zip_path],
                            capture_output=True, text=True)
    return result.returncode == 0, (result.stdout + result.stderr).strip()


# ----------------------------------------------------------------- main
def main(argv=None):
    parser = argparse.ArgumentParser(description="Make an OrthoStudyModel release.")
    parser.add_argument("version", help="new version, e.g. 0.7.0")
    parser.add_argument("--blender")
    parser.add_argument("--bpy", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--allow-skipped", action="store_true")
    parser.add_argument("--no-git", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        old = current_version()
        if parse_version(args.version) <= parse_version(old):
            raise ReleaseError(f"{args.version} is not higher than the current version {old}")
        if not args.no_git:
            check_clean_tree()
            check_no_blanks()
        print(f"Release {old} -> {args.version}")

        if args.skip_tests:
            print("1. Tests: SKIPPED (--skip-tests)")
        else:
            print("1. Running all tests ...")
            test_args = ["--bpy"] if args.bpy else (["--blender", args.blender] if args.blender else [])
            if not args.allow_skipped:
                test_args.append("--strict")
            if run_tests.main(test_args) != 0:
                raise ReleaseError("Tests did not all pass (see above). Nothing was changed.")

        if args.dry_run:
            print("\nDry run: checks and tests passed. Nothing was changed.")
            return 0

        today = datetime.date.today().isoformat()
        set_manifest_version(args.version)
        print(f"2. blender_manifest.toml: version = \"{args.version}\"")
        if update_changelog(args.version, today):
            print(f"3. CHANGELOG.md: section v{args.version} dated {today}")
        else:
            print(f"3. CHANGELOG.md: empty section v{args.version} added. FILL IT IN and amend the commit.")

        set_citation(args.version, today)
        print(f"3. CITATION.cff: version {args.version}, {today}")

        out = os.path.join(DIST, f"v{args.version}")
        os.makedirs(out, exist_ok=True)
        install = os.path.join(out, "ortho_study_model_install.zip")
        n_install = zip_folder(PACKAGE, install, "", ALWAYS_EXCLUDE + manifest_excludes(),
                               extra=[os.path.join(REPO, name) for name in LICENCE_FILES])
        print(f"4. {install} ({n_install} files)")

        blender = None if args.bpy else run_tests.find_blender(args.blender)
        if blender:
            ok, output = validate_with_blender(blender, install)
            print(f"5. Blender validate: {'OK' if ok else 'FAILED'}\n{output}")
            if not ok:
                if not args.no_git:
                    git("checkout", "--", MANIFEST, CHANGELOG, CITATION)
                raise ReleaseError("The install zip did not validate; version, CHANGELOG and "
                                   "CITATION.cff were put back. Fix the problem and run again.")
        else:
            print("5. Blender validate: skipped (no Blender program found)")

        if args.no_git:
            print("6. git: skipped (--no-git)")
        else:
            git("add", MANIFEST, CHANGELOG, CITATION)
            git("commit", "-m", f"Release v{args.version}")
            git("tag", f"v{args.version}")
            print(f"6. git: commit 'Release v{args.version}', tag v{args.version}")

        full = os.path.join(out, "ortho_study_model_full_with_tests.zip")
        n_full = zip_folder(REPO, full, "ortho-study-model/", ALWAYS_EXCLUDE)
        print(f"7. {full} ({n_full} files)")
    except ReleaseError as e:
        print(f"\nRELEASE STOPPED: {e}")
        return 1

    print(f"\nRelease v{args.version} done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
