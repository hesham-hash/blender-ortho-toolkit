# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The user's own report script (core/extra_report.py).
Run from the repo root:  python -m pytest tests
"""
import os
import re

import pytest
import yaml

from core.analyses import run_all
from core.extra_report import ExtraReportError, run_extra_report

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "data", "synthetic", "case.yaml")


@pytest.fixture
def results():
    with open(CASE, encoding="utf-8") as f:
        return run_all(yaml.safe_load(f))


def script(folder, text):
    path = folder / "my_report.py"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_gets_the_results_and_returns_its_files(tmp_path, results):
    path = script(tmp_path, "def write_report(results, yaml_path, version):\n"
                            "    names = [module.NAME for module, _ in results.done]\n"
                            "    out = yaml_path + '.txt'\n"
                            "    open(out, 'w').write(version + ' ' + ' '.join(names))\n"
                            "    return [out]\n")
    report = str(tmp_path / "T0_measurements.yaml")
    assert run_extra_report(path, results, report, "0.13.0") == [report + ".txt"]
    text = open(report + ".txt").read()
    assert text.startswith("0.13.0 ") and "bolton" in text
    assert sorted(os.listdir(tmp_path)) == ["T0_measurements.yaml.txt", "my_report.py"]


def test_a_change_in_the_script_works_at_once(tmp_path, results):
    for name in ("a", "b"):
        path = script(tmp_path, f"def write_report(*args):\n    return ['/{name}']\n")
        assert run_extra_report(path, results, "x.yaml", "1") == [os.path.abspath(f"/{name}")]


def test_may_return_nothing(tmp_path, results):
    path = script(tmp_path, "def write_report(*args):\n    pass\n")
    assert run_extra_report(path, results, "x.yaml", "1") == []


@pytest.mark.parametrize("text, message", [
    ("def write_report(*args):\n    x = 1\n    return {}['key']\n", "my_report.py, line 3: KeyError: 'key'"),
    ("def write_report(*args):\n    import json\n    json.loads('{')\n", "my_report.py, line 3: JSONDecodeError"),
    ("import sys\nsys.exit('stop')\n", "my_report.py, line 2: SystemExit: stop"),
    ("x = 1\ndef write_report(:\n", "my_report.py, line 2: SyntaxError"),
    ("x = 1\n", "my_report.py: it has no function write_report"),
])
def test_a_mistake_names_the_script_and_line(tmp_path, results, text, message):
    with pytest.raises(ExtraReportError) as e:
        run_extra_report(script(tmp_path, text), results, "x.yaml", "1")
    assert str(e.value).startswith(message), str(e.value)


def test_the_example_in_the_manual_works(tmp_path, results):
    page = open(os.path.join(HERE, "..", "docs", "report.md"), encoding="utf-8").read()
    example, = re.findall(r"```python\n(.*?)```", page, re.DOTALL)
    yaml_path = str(tmp_path / "T0_measurements.yaml")
    written, = run_extra_report(script(tmp_path, example), results, yaml_path, "0.13.0")
    assert written == str(tmp_path / "T0_measurements_summary.txt")
    text = open(written, encoding="utf-8").read()
    ratio = dict((m.NAME, r) for m, r in results.done)["bolton"]["overall_ratio"]
    assert "0.13.0" in text and f"{ratio:.1f}" in text
