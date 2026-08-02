#!/usr/bin/env python3
"""Fail closed when a UI phase file has no resolvable visual reference.

The failure this exists to prevent: a mockup gets paraphrased into phase files
instead of linked, and acceptance criteria certify *structure* rather than
*appearance*. A phase file said to use `SectionHeader eyebrow=...` and its AC read
"renders as a `Card` with a section eyebrow." The implementor complied exactly.
Nine days later one commit touched 16 files across 3 tabs to undo it. The plan
specified the wrong mode and the AC ratified it — no amount of implementor
diligence catches that, and no prose instruction does either.

So this is deterministic and runs before an implementor is dispatched. For each
`phase_*.md` in an impl-plan dir:

  1. Classify UI vs non-UI from the Files section (.tsx/.jsx/.vue/.css/.scss).
  2. If UI, require a `## Visual reference` block whose Artifact is repo-relative
     and exists, whose Vocabulary resolves, and which is backed by at least one
     `[visual]`-tagged AC.
  3. Reject any `Concepts used` entry absent from VOCABULARY.md's concept table —
     the check that stops a phase file inventing `eyebrow` for an in-tab heading.

Stdlib only, hermetic: pure predicates plus a thin I/O driver, same shape as
scripts/check-frontmatter.py.

Usage:
    check_phase_visual_reference.py <impl-plan-dir> [--repo-root PATH]
    check_phase_visual_reference.py --report [--repo-root PATH]

`--report` walks every docs/impl-plans/*/phase_*.md and prints a worklist of
non-compliant UI phases, always exiting 0. It is a backlog, not a gate.
"""

import re
import sys
from pathlib import Path

UI_EXTENSIONS = (".tsx", ".jsx", ".vue", ".css", ".scss")

FILES_HEADING_RE = re.compile(r"^\s*(?:#{1,6}\s*Files\b.*|\*\*Files[^*]*:\*\*.*)$", re.IGNORECASE)
ANY_HEADING_RE = re.compile(r"^\s*#{1,6}\s+\S")
VISUAL_REF_HEADING_RE = re.compile(r"^\s*#{1,6}\s*Visual reference\s*$", re.IGNORECASE)
VISUAL_AC_RE = re.compile(r"\[visual\]", re.IGNORECASE)
CONCEPT_TABLE_HEADING_RE = re.compile(r"^\s*#{1,6}\s*Visual concepts\b", re.IGNORECASE)


def _field(block: str, name: str) -> str | None:
    """Pull `- **Name:** value` out of a Visual reference block."""
    # The `:` may sit inside the bold span (`**Artifact:**`) or outside it
    # (`**Artifact**:`); both spellings appear in the schema examples.
    pattern = re.compile(
        rf"^\s*[-*+]?\s*\*{{0,2}}\s*{re.escape(name)}\s*\*{{0,2}}\s*:\s*\*{{0,2}}\s*(.+?)\s*$",
        re.IGNORECASE | re.MULTILINE,
    )
    match = pattern.search(block)
    if not match:
        return None
    # Strip trailing inline comments and decoration the schema examples use.
    value = re.sub(r"\s+#.*$", "", match.group(1))
    return value.strip().strip("`").strip("*").strip() or None


def _section(text: str, heading_re: re.Pattern[str]) -> str | None:
    """Return the body under the first heading matching `heading_re`."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if heading_re.match(line):
            body: list[str] = []
            for following in lines[i + 1 :]:
                if ANY_HEADING_RE.match(following) or FILES_HEADING_RE.match(following):
                    break
                body.append(following)
            return "\n".join(body)
    return None


# --- pure predicates ---------------------------------------------------------


def files_section(text: str) -> str | None:
    """The phase file's Files section, however it is spelled."""
    return _section(text, FILES_HEADING_RE)


def is_ui_phase(text: str) -> bool:
    """True when the Files section names a UI file.

    Scoped to the Files section on purpose: prose elsewhere in a phase file
    routinely mentions `.css` in passing, and treating that as a UI phase would
    make the gate fire on non-UI work and get itself disabled.
    """
    section = files_section(text)
    if section is None:
        return False
    lowered = section.lower()
    return any(ext in lowered for ext in UI_EXTENSIONS)


def visual_reference_block(text: str) -> str | None:
    return _section(text, VISUAL_REF_HEADING_RE)


def has_visual_ac(text: str) -> bool:
    return VISUAL_AC_RE.search(text) is not None


def normalize_concept(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().strip("\"'").lower()


def parse_concepts_used(block: str) -> list[str]:
    raw = _field(block, "Concepts used")
    if not raw:
        return []
    return [normalize_concept(c) for c in raw.split(";") if normalize_concept(c)]


def parse_vocabulary_concepts(text: str) -> set[str]:
    """First column of the `Visual concepts → canonical component + mode` table."""
    section = _section(text, CONCEPT_TABLE_HEADING_RE)
    if section is None:
        return set()
    concepts = set()
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells:
            continue
        first = cells[0]
        # Skip the header row and the |---|---| separator.
        if not first or set(first) <= set("-: ") or first.lower() == "concept":
            continue
        concepts.add(normalize_concept(first))
    return concepts


def is_repo_relative(path_value: str) -> bool:
    return not (path_value.startswith("/") or path_value.startswith("~"))


def check_phase_text(text: str, rel_label: str, repo_root: Path) -> list[str]:
    """All defects for one phase file. Empty list means compliant."""
    if not is_ui_phase(text):
        return []

    block = visual_reference_block(text)
    if block is None:
        return [f"{rel_label}: UI phase has no ## Visual reference block"]

    defects: list[str] = []

    artifact = _field(block, "Artifact")
    if not artifact:
        defects.append(f"{rel_label}: ## Visual reference block has no Artifact field")
    elif not is_repo_relative(artifact):
        defects.append(
            f"{rel_label}: Artifact must be repo-relative, got {artifact!r} "
            "(absolute paths and ~ resolve on one machine only)"
        )
    elif not (repo_root / artifact).exists():
        defects.append(f"{rel_label}: Artifact does not exist on disk: {artifact}")

    vocabulary = _field(block, "Vocabulary")
    if not vocabulary:
        defects.append(f"{rel_label}: ## Visual reference block has no Vocabulary field")
    elif not is_repo_relative(vocabulary):
        defects.append(
            f"{rel_label}: Vocabulary must be repo-relative, got {vocabulary!r}"
        )
    else:
        vocab_path = repo_root / vocabulary
        if not vocab_path.exists():
            defects.append(f"{rel_label}: Vocabulary does not exist on disk: {vocabulary}")
        else:
            known = parse_vocabulary_concepts(vocab_path.read_text())
            for concept in parse_concepts_used(block):
                if concept not in known:
                    defects.append(
                        f"{rel_label}: concept {concept!r} is not in the vocabulary concept "
                        f"table ({vocabulary}) -- add the row or use the canonical concept"
                    )

    if not has_visual_ac(text):
        defects.append(
            f"{rel_label}: UI phase has no [visual]-tagged acceptance criterion "
            "(a structural AC cannot certify appearance)"
        )

    return defects


# --- thin I/O driver ---------------------------------------------------------


def phase_files(plan_dir: Path) -> list[Path]:
    return sorted(plan_dir.glob("phase_*.md"))


def check_plan_dir(plan_dir: Path, repo_root: Path) -> tuple[list[str], int]:
    defects: list[str] = []
    files = phase_files(plan_dir)
    for path in files:
        try:
            rel_label = str(path.relative_to(repo_root))
        except ValueError:
            rel_label = str(path)
        defects.extend(check_phase_text(path.read_text(), rel_label, repo_root))
    return defects, len(files)


def run_report(repo_root: Path) -> int:
    plans_root = repo_root / "docs" / "impl-plans"
    if not plans_root.is_dir():
        print(f"No {plans_root.relative_to(repo_root)}/ directory -- nothing to report.")
        return 0

    total_defects = 0
    for plan_dir in sorted(p for p in plans_root.iterdir() if p.is_dir()):
        defects, _ = check_plan_dir(plan_dir, repo_root)
        if defects:
            total_defects += len(defects)
            print(f"{plan_dir.relative_to(repo_root)}:")
            for d in defects:
                print(f"  - {d}")

    if total_defects:
        print(f"\n{total_defects} visual-reference defect(s) across all impl-plans (worklist only).")
    else:
        print("No visual-reference defects found in docs/impl-plans/.")
    return 0


def main(argv: list[str]) -> int:
    repo_root = Path(__file__).resolve().parent.parent
    report = False
    target: str | None = None

    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--report":
            report = True
        elif arg == "--repo-root":
            if not args:
                print("--repo-root requires a path", file=sys.stderr)
                return 2
            repo_root = Path(args.pop(0)).resolve()
        elif arg in ("-h", "--help"):
            print(__doc__)
            return 0
        elif arg.startswith("-"):
            print(f"unknown argument: {arg}", file=sys.stderr)
            return 2
        else:
            target = arg

    if report:
        return run_report(repo_root)

    if target is None:
        print("usage: check_phase_visual_reference.py <impl-plan-dir> | --report", file=sys.stderr)
        return 2

    plan_dir = Path(target)
    if not plan_dir.is_absolute():
        plan_dir = repo_root / plan_dir
    if not plan_dir.is_dir():
        print(f"{target}: not a directory", file=sys.stderr)
        return 2

    defects, n_phases = check_plan_dir(plan_dir, repo_root)
    if defects:
        print("Visual-reference gate FAILED:")
        for d in defects:
            print(f"  - {d}")
        return 1

    print(f"Visual-reference gate OK: {n_phases} phase file(s) checked in {plan_dir.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
