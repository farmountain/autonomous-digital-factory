"""AST, complexity and dependency analysis (W13-L3).

The analyzer measures the working tree directly: functions, classes, decision
points and imports. A package analysis also detects circular imports. Baseline
provenance (commit, tool version) is recorded by callers.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path

TOOL_VERSION = "cec-analyzer-0.1.0"
_DECISIONS = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.BoolOp)


@dataclass(frozen=True)
class FileMetrics:
    path: str
    functions: int
    classes: int
    max_cyclomatic: int
    imports: tuple[str, ...]
    lines: int


@dataclass
class PackageMetrics:
    files: list[FileMetrics] = field(default_factory=list)
    circular: list[tuple[str, str]] = field(default_factory=list)

    @property
    def functions(self) -> int:
        return sum(item.functions for item in self.files)

    @property
    def classes(self) -> int:
        return sum(item.classes for item in self.files)

    @property
    def max_cyclomatic(self) -> int:
        return max((item.max_cyclomatic for item in self.files), default=0)


def _complexity(node: ast.AST) -> int:
    return 1 + sum(1 for child in ast.walk(node) if isinstance(child, _DECISIONS))


def analyze_file(path: Path) -> FileMetrics:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module.split(".")[0])
    max_complexity = max((_complexity(node) for node in functions), default=1)
    return FileMetrics(
        path=str(path),
        functions=len(functions),
        classes=len(classes),
        max_cyclomatic=max_complexity,
        imports=tuple(sorted(set(imports))),
        lines=len(path.read_text(encoding="utf-8").splitlines()),
    )


def analyze_package(root: Path) -> PackageMetrics:
    metrics = PackageMetrics()
    graph: dict[str, set[str]] = {}
    for path in sorted(root.rglob("*.py")):
        item = analyze_file(path)
        metrics.files.append(item)
        module = path.stem
        graph[module] = {
            name for name in item.imports if (root / f"{name}.py").exists()
        }
    for module, imports in graph.items():
        for target in imports:
            if module in graph.get(target, set()):
                pair = tuple(sorted((module, target)))
                if pair not in metrics.circular:
                    metrics.circular.append(pair)
    return metrics
