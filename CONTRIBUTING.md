# Contributing

## Never send patient data

Intraoral scans, .blend files made from them, and pictures of them are health data and can identify a
patient. Do not attach them to an issue, a pull request or a commit, not even for a moment: the
history keeps them. Describe the problem in words, or show it on a synthetic or typodont model.

## Report a problem

Open an issue with:

- the version of the toolkit and of Blender, and your operating system;
- what you did, what you expected and what happened;
- the lines of the log file about the error (Preferences > Add-ons > OrthoStudyModel > **Open Log
  Folder**). Read them first and remove folder and file names that say too much.

If you think a value is wrong, say which one, with the landmark coordinates (made-up ones are fine)
and the result you expected.

## Change the code

1. Switch on the commit check once, in your copy of the repository:

       git config core.hooksPath scripts/hooks

   It stops a commit that holds a scan, a .blend file, a picture outside `docs/images/`, a very large
   file, or a path of your own computer.
2. Read [How to add a tool](docs/developer/adding-a-tool.md) and
   [How to add an analysis](docs/developer/analyses.md).
3. Run all tests: `python scripts/run_tests.py`
   ([how](docs/developer/testing-and-release.md)). New calculations need a test with a known result.
   Tests use synthetic data only.
4. Do not change how an existing value is calculated without an issue about it first. Such a change
   needs a line in [CHANGELOG.md](CHANGELOG.md) that says how large the difference is.
5. If an AI tool helped, add a line to [AI_USAGE.md](AI_USAGE.md).

New files start with the same two licence lines as the others. By contributing you agree that your
contribution is under the project's licence, GPL-3.0-or-later.
