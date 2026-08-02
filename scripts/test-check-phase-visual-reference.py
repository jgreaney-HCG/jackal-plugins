#!/usr/bin/env python3
"""Tests for check_phase_visual_reference.py.

Run: python3 scripts/test-check-phase-visual-reference.py

Every case builds a throwaway fixture repo under tempfile — never the live tree.
Negative cases assert the specific non-zero exit code AND the expected message.
A test that only asserts "it ran" would pass vacuously, which is worse than no
test at all: the whole point of this gate is that it fails closed.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_phase_visual_reference.py"

passed = 0
failed = 0
errors: list[str] = []


def record(ok: bool, label: str, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        errors.append(f"FAIL [{label}]{': ' + detail if detail else ''}")


VOCABULARY = """# Visual vocabulary — fixture

Extracted from: docs/design-plans/assets/fixture/index.html

## Token crosswalk
| Mockup alias | Value | Canonical app token |
|---|---|---|
| --car | #5d013a | --color-aubergine-700 |

## Visual concepts → canonical component + mode
| Concept | Mockup class | Canonical component | Mode/props | Applies to |
|---|---|---|---|---|
| In-tab section heading | .seclbl | SectionHeader | title | ALL tab bodies |
| Rail label | (rail eyebrow) | SectionHeader | eyebrow | EngagementRail only |
| Card frame | .card | Card | default | ALL tab bodies |

## Primitives that must exist before any slice starts
- [x] Card, SectionHeader
"""


def phase_ui(
    *,
    block: bool = True,
    artifact: str = "docs/design-plans/assets/fixture/index.html",
    vocabulary: str = "docs/design-plans/assets/fixture/VOCABULARY.md",
    concepts: str = "in-tab section heading; card frame",
    visual_ac: bool = True,
) -> str:
    """A UI phase file. Knobs correspond one-to-one with the defect classes."""
    parts = ["# Phase 01 — Roles tab benchmark band", "", "## Files", "", "- `src/RolesTab.tsx`", ""]
    if block:
        parts += [
            "## Visual reference",
            "",
            f"- **Artifact:** {artifact}",
            "- **Region:** roles-benchmark-band",
            f"- **Vocabulary:** {vocabulary}",
            f"- **Concepts used:** {concepts}",
            "",
        ]
    parts += ["## Acceptance criteria", ""]
    parts.append("- **AC1.1 [functional]** the slider persists and the readout updates.")
    if visual_ac:
        parts.append(
            "- **AC1.2 [visual]** the band matches the reference on heading mode "
            "(`SectionHeader` **title**, per VOCABULARY concept \"in-tab section heading\")."
        )
    return "\n".join(parts) + "\n"


PHASE_NON_UI = """# Phase 02 — Wire the API route

## Files

- `src/server/routes.py`
- `docs/notes.md`

## Acceptance criteria

- **AC2.1 [functional]** the route returns 200 with the expected payload.
"""


def build_repo(root: Path, phases: dict[str, str], *, with_assets: bool = True) -> Path:
    """Lay out a fixture repo: a plan dir of phase files plus design assets."""
    plan = root / "docs" / "impl-plans" / "40-fixture"
    plan.mkdir(parents=True)
    for name, text in phases.items():
        (plan / name).write_text(text)
    if with_assets:
        assets = root / "docs" / "design-plans" / "assets" / "fixture"
        assets.mkdir(parents=True)
        (assets / "index.html").write_text("<html><body>mockup</body></html>\n")
        (assets / "VOCABULARY.md").write_text(VOCABULARY)
    return plan


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo-root", str(root), *args],
        capture_output=True,
        text=True,
    )


def case(label: str, phases: dict[str, str], *, expect_rc: int, expect_msg: str = "") -> None:
    """Run the checker over a fixture and assert exit code (and message if given)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        plan = build_repo(root, phases)
        result = run(root, str(plan))
        out = result.stdout + result.stderr

        if expect_rc == 0:
            record(result.returncode == 0, label, f"expected exit 0, got {result.returncode}: {out}")
            return

        if result.returncode == 0:
            record(False, label, f"expected non-zero exit, got 0 (gate passed vacuously): {out}")
            return
        if result.returncode != expect_rc:
            record(False, label, f"expected exit {expect_rc}, got {result.returncode}: {out}")
            return
        if expect_msg and expect_msg not in out:
            record(False, label, f"exit {expect_rc} but message {expect_msg!r} absent from: {out}")
            return
        # A defect must always be attributed to a specific phase file.
        if "phase_01.md" not in out:
            record(False, label, f"failure did not name the offending phase file: {out}")
            return
        record(True, label)


# ============================================================
# Positive cases
# ============================================================
case("compliant UI phase passes", {"phase_01.md": phase_ui()}, expect_rc=0)

case(
    "non-UI phase with no visual reference block passes",
    {"phase_01.md": PHASE_NON_UI},
    expect_rc=0,
)

case(
    "compliant UI phase alongside a non-UI phase passes",
    {"phase_01.md": phase_ui(), "phase_02.md": PHASE_NON_UI},
    expect_rc=0,
)

# ============================================================
# Negative cases — each asserts the specific exit code and message
# ============================================================
case(
    "UI phase with no visual reference block fails",
    {"phase_01.md": phase_ui(block=False)},
    expect_rc=1,
    expect_msg="no ## Visual reference block",
)

case(
    "absolute artifact path fails",
    {"phase_01.md": phase_ui(artifact="/Users/jgreaney/Downloads/mockup.html")},
    expect_rc=1,
    expect_msg="Artifact must be repo-relative",
)

case(
    "tilde artifact path fails",
    {"phase_01.md": phase_ui(artifact="~/Downloads/mockup.html")},
    expect_rc=1,
    expect_msg="Artifact must be repo-relative",
)

case(
    "non-existent artifact path fails",
    {"phase_01.md": phase_ui(artifact="docs/design-plans/assets/fixture/nope.html")},
    expect_rc=1,
    expect_msg="Artifact does not exist",
)

case(
    "unresolvable vocabulary fails",
    {"phase_01.md": phase_ui(vocabulary="docs/design-plans/assets/fixture/NOPE.md")},
    expect_rc=1,
    expect_msg="Vocabulary does not exist",
)

case(
    "missing [visual] AC fails",
    {"phase_01.md": phase_ui(visual_ac=False)},
    expect_rc=1,
    expect_msg="no [visual]-tagged acceptance criterion",
)

case(
    "concept absent from vocabulary fails",
    {"phase_01.md": phase_ui(concepts="in-tab section heading; invented concept")},
    expect_rc=1,
    expect_msg="not in the vocabulary concept table",
)

# The wrong-mode-but-plausible case from #411: `Rail label` is a real vocabulary
# row, so it must PASS the concept check. The gate's job here is resolvability,
# not taste — mode conformance is the implementor's gate and the [visual] AC.
case(
    "a real but different vocabulary concept still resolves",
    {"phase_01.md": phase_ui(concepts="rail label")},
    expect_rc=0,
)

# Concept matching must be case- and whitespace-insensitive, or every phase file
# has to reproduce the table's exact casing to pass.
case(
    "concept matching is case- and whitespace-insensitive",
    {"phase_01.md": phase_ui(concepts="  IN-TAB   Section Heading ; Card Frame")},
    expect_rc=0,
)

# ============================================================
# --report mode: a worklist, never a gate
# ============================================================
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    build_repo(root, {"phase_01.md": phase_ui(block=False), "phase_02.md": PHASE_NON_UI})
    result = run(root, "--report")
    out = result.stdout + result.stderr
    record(
        result.returncode == 0,
        "--report exits 0 even when it finds defects",
        f"got {result.returncode}: {out}",
    )
    record(
        "phase_01.md" in out,
        "--report lists the offending UI phase",
        f"phase_01.md absent from: {out}",
    )
    record(
        "phase_02.md" not in out,
        "--report does not list compliant/non-UI phases as defects",
        f"phase_02.md unexpectedly present in: {out}",
    )

# --report must not crash when there is no docs/impl-plans/ at all.
with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), "--report")
    record(
        result.returncode == 0,
        "--report handles a missing docs/impl-plans/ gracefully",
        f"got {result.returncode}: {result.stdout + result.stderr}",
    )

# ============================================================
# Usage errors fail loudly rather than passing as "nothing to check"
# ============================================================
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    result = run(root, str(root / "docs" / "impl-plans" / "does-not-exist"))
    out = result.stdout + result.stderr
    record(
        result.returncode != 0 and "not a directory" in out,
        "a non-existent plan dir exits non-zero with 'not a directory'",
        f"rc={result.returncode} out={out}",
    )

# ============================================================
# Results
# ============================================================
print()
if errors:
    for e in errors:
        print(e)
    print()

total = passed + failed
print(f"{passed}/{total} tests passed, {failed} failed")
sys.exit(1 if failed > 0 else 0)
