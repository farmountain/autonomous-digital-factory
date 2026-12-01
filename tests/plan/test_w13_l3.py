"""W13-L3 — AST and package analysis."""

from __future__ import annotations

from pathlib import Path

from adf.cec.analyzer import analyze_file, analyze_package


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_file_metrics_count_functions_classes_and_decisions(tmp_path):
    target = tmp_path / "mod.py"
    write(
        target,
        "import os\n\nclass A:\n    pass\n\n"
        "def f(x):\n    if x:\n        return 1\n"
        "    for i in x:\n        if i:\n            return i\n    return 0\n",
    )
    metrics = analyze_file(target)
    assert metrics.functions == 1
    assert metrics.classes == 1
    assert metrics.max_cyclomatic >= 4
    assert "os" in metrics.imports


def test_negative_package_analysis_detects_circular_imports(tmp_path):
    write(tmp_path / "a.py", "import b\n")
    write(tmp_path / "b.py", "import a\n")
    result = analyze_package(tmp_path)
    assert ("a", "b") in result.circular
    assert result.functions == 0


def test_package_analysis_is_clean_for_acyclic_imports(tmp_path):
    write(tmp_path / "a.py", "import b\n")
    write(tmp_path / "b.py", "x = 1\n")
    assert analyze_package(tmp_path).circular == []
