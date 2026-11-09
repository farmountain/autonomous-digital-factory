"""Spec-conformance check for Week 1 section 10 (Architecture Decision Records).

Encodes the requirements from the lab text:

- ADR-001 must carry the exact structure and required content of the handout.
- ADR-002 must answer four questions: why no direct acceptance, why Evidence,
  why an agent's self-declaration is untrusted, and which verification duties
  stay apart from code generation.
- Every test or invariant an ADR cites must still exist in the code.

Run: .venv/bin/python scripts/verify_adrs.py
"""

import re
import sys
from pathlib import Path

from adf.core.state_machine import ALLOWED_TRANSITIONS
from adf.models.artifact import ArtifactKind

ADR_DIR = Path("docs/adr")
ADR_001 = ADR_DIR / "ADR-001-unified-artifact-model.md"
ADR_002 = ADR_DIR / "ADR-002-evidence-gated-state-transition.md"

failures: list[str] = []
checks = 0


def check(label: str, fn) -> None:
    global checks
    checks += 1
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - a failed clause is a data point
        failures.append(f"{label}: {type(exc).__name__}: {exc}")
        print(f"FAIL  {label}  ({type(exc).__name__}: {exc})")
    else:
        print(f"ok    {label}")


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def parse_sections(text: str) -> list[tuple[int, str, str]]:
    """Return (level, title, body) for every markdown heading."""

    sections: list[tuple[int, str, str]] = []
    level, title, body = 0, "", []
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.*)$", line)
        if match:
            sections.append((level, title, "\n".join(body).strip()))
            level, title, body = len(match.group(1)), match.group(2).strip(), []
        else:
            body.append(line)
    sections.append((level, title, "\n".join(body).strip()))
    return [item for item in sections if item[1]]


def section(sections, needle: str) -> str:
    """Body of the first section whose title matches; heading text included."""
    for _level, title, body in sections:
        if needle.lower() in title.lower():
            return f"{title}\n{body}"
    raise AssertionError(f"no section matching {needle!r}")


def body_of(sections, needle: str) -> str:
    """Body of a matched section, without its heading line."""
    return section(sections, needle).split("\n", 1)[1].strip()


def bullets(body: str) -> list[str]:
    return [
        line.strip()[2:].strip()
        for line in body.splitlines()
        if line.strip().startswith("- ")
    ]


def numbered(body: str) -> list[str]:
    return [ln for ln in body.splitlines() if re.match(r"^\s*\d+\.\s", ln)]


def module_tests() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in sorted(Path("tests").glob("test_*.py")):
        names = set(re.findall(r"^def (test_\w+)\(", path.read_text(), re.M))
        found[path.as_posix()] = names
    return found


def check_adr_001() -> None:
    text = ADR_001.read_text()
    sections = parse_sections(text)

    expect(
        text.startswith("# ADR-001: Unified Digital Artifact Model"),
        "ADR-001 title",
    )

    required = ["Status", "Context", "Decision", "Alternatives", "Rationale"]
    required += ["Consequences", "Validation"]
    titles = [title for _level, title, _body in sections]
    for name in required:
        expect(name in titles, f"missing heading {name!r}; have {titles}")

    expect(body_of(sections, "Status") == "Accepted", "Status must be Accepted")

    decision = bullets(section(sections, "Decision"))
    expected_items = {
        "Unique identity",
        "Kind",
        "Specification",
        "Dependencies",
        "Version",
        "Evidence references",
    }
    expect(
        {item.lower() for item in decision} == {i.lower() for i in expected_items},
        f"Decision bullets differ: {decision}",
    )

    expect(len(numbered(section(sections, "Alternatives"))) == 3, "3 alternatives")

    consequences = section(sections, "Consequences")
    expect("Positive:" in consequences and "Negative:" in consequences, "signs")
    positive = consequences.split("Negative:")[0]
    negative = consequences.split("Negative:")[1]
    expect(len(bullets(positive)) >= 3, "at least 3 positive consequences")
    expect(len(bullets(negative)) >= 2, "at least 2 negative consequences")

    kinds = bullets(section(sections, "Validation"))
    expect(len(kinds) >= 6, "Validation must list at least 6 artifact kinds")
    known = {kind.name for kind in ArtifactKind}
    for label in kinds:
        expect(
            label.upper().replace(" ", "_") in known,
            f"Validation kind {label!r} not in ArtifactKind",
        )


def check_adr_002() -> None:
    text = ADR_002.read_text()
    sections = parse_sections(text)

    expect(
        text.startswith("# ADR-002: Evidence-Gated State Transition"),
        "ADR-002 title",
    )
    expect(body_of(sections, "Status") == "Accepted", "Status must be Accepted")

    titles = [title for _l, title, _b in sections]
    for name in ("Context", "Decision", "Consequences", "Validation"):
        expect(any(name in title for title in titles), f"missing {name}")
    expect(
        any("Alternative" in title for title in titles),
        "missing Alternatives section",
    )

    # Q1: why a task cannot be accepted directly.
    decision = section(sections, "Decision")
    expect("ACCEPTED" in decision, "Decision must discuss ACCEPTED")
    expect(
        any(word in decision for word in ("whitelist", "frozen", "transition")),
        "Decision must state the enforcement mechanism",
    )

    # Q2: why Evidence is required instead of a status flag.
    why = section(sections, "instead of a status flag")
    expect(len(why) >= 200, "Q2 answer is too thin")
    for word in ("claim", "record", "subject"):
        expect(word in why.lower(), f"Q2 answer must mention {word!r}")

    # Q3: why an agent's self-declaration is untrusted.
    untrusted = section(sections, "not Evidence")
    expect(len(untrusted) >= 200, "Q3 answer is too thin")
    for word in ("claim", "trusted", "executor"):
        expect(word in untrusted.lower(), f"Q3 answer must mention {word!r}")

    # Q4: responsibilities isolated from code generation.
    isolation = section(sections, "separate from code generation")
    items = numbered(isolation)
    expect(len(items) >= 4, f"expected >=4 isolated duties, found {len(items)}")
    joined = isolation.lower()
    for word in ("executor", "sha", "sign", "re-execution"):
        expect(word in joined, f"Q4 answer must mention {word!r}")

    # Cited facts must still hold.
    expect(
        str(len(ALLOWED_TRANSITIONS)) in decision,
        f"ADR says {len(ALLOWED_TRANSITIONS)} edges but the table disagrees",
    )
    expect(len(ALLOWED_TRANSITIONS) == 11, "transition table must have 11 edges")


def check_cited_tests_exist() -> None:
    available = module_tests()
    all_names = {name for names in available.values() for name in names}

    total = 0
    for adr in (ADR_001, ADR_002):
        text = adr.read_text()
        refs = re.findall(r"`(tests/[\w_]+\.py)::(\w+)`", text)
        shorthands = re.findall(r"`::(\w+)`", text)
        total += len(refs) + len(shorthands)
        for path, name in refs:
            expect(path in available, f"{adr.name}: missing {path}")
            expect(name in available[path], f"{adr.name}: {path} has no {name}")
        for name in shorthands:
            expect(name in all_names, f"{adr.name}: no test named {name}")

    expect(total >= 6, f"ADRs cite only {total} tests")


def main() -> int:
    print("Week 1 section 10 conformance — Architecture Decision Records\n")

    print("ADR-001")
    check("structure and required content match the handout", check_adr_001)
    print("\nADR-002")
    check("answers the four required questions", check_adr_002)
    print("\ncross-references")
    check("every cited test exists", check_cited_tests_exist)

    print(f"\n{checks - len(failures)}/{checks} clauses conform")
    if failures:
        print("\nFAILURES")
        for item in failures:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
