#!/usr/bin/env python3
"""Shell-script reference gate for the jackal marketplace.

`trace-deps.sh` traces agent/skill/command cross-references. It does **not**
look at shell paths, so a call site naming a script that does not exist passes
CI silently -- and a gate that cannot be found is a gate that does not run.

Three checks, all mechanical:

1. **No dangling script paths.** Every `plugins/<p>/scripts/<f>` path mentioned
   in any plugin markdown must exist on disk.
2. **Duplicated bootstraps stay byte-identical.** `collision-gate.sh` ships in
   two plugins so either can bootstrap the lookup; if the copies drift, the
   single-source guarantee is gone. Compared byte-for-byte.
3. **The dead branch glob stays dead.** `git branch --list 'feature/*'` matched
   no real branch name, so those gates returned empty and read as "no
   collisions". Any reintroduction fails CI.

Exit 0 if clean, 1 otherwise. Stdlib only.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Bootstraps intentionally shipped in more than one plugin. Each entry is a list
# of paths that must all be byte-identical to the first.
IDENTICAL_COPIES = [
    [
        "plugins/jackal-plan-and-execute/scripts/collision-gate.sh",
        "plugins/jackal-supervisor/scripts/collision-gate.sh",
    ],
]

# The glob that made four collision gates inert. Never allowed back.
FORBIDDEN_PATTERNS = [
    (
        r"git branch --list ['\"]feature/\*",
        "the dead 'feature/*' branch glob (matches no real branch name; "
        "use scripts/collision-gate.sh instead)",
    ),
]

SCRIPT_REF_RE = re.compile(r"plugins/[a-z0-9-]+/scripts/[A-Za-z0-9_.-]+\.(?:sh|py)")


def markdown_files() -> list[Path]:
    """Plugin markdown only.

    Deliberately excludes the plugins' own test scripts: those quote the
    forbidden pattern in their assertion text, and matching that would be a
    self-inflicted failure rather than a real callsite regression.
    """
    return sorted(ROOT.glob("plugins/**/*.md"))


def check_dangling() -> list[str]:
    """Every plugins/*/scripts/* path named in plugin markdown must exist."""
    errors = []
    for md in markdown_files():
        text = md.read_text()
        rel_md = md.relative_to(ROOT)
        for ref in sorted(set(SCRIPT_REF_RE.findall(text))):
            if not (ROOT / ref).is_file():
                errors.append(f"{rel_md}: dangling script path '{ref}' (no such file)")
    return errors


def check_identical() -> list[str]:
    errors = []
    for group in IDENTICAL_COPIES:
        canonical = ROOT / group[0]
        if not canonical.is_file():
            errors.append(f"{group[0]}: canonical copy is missing")
            continue
        expected = canonical.read_bytes()
        for other in group[1:]:
            path = ROOT / other
            if not path.is_file():
                errors.append(f"{other}: required byte-identical copy of {group[0]} is missing")
            elif path.read_bytes() != expected:
                errors.append(
                    f"{other}: has drifted from {group[0]} -- these must be byte-identical "
                    "(copy the canonical file over it)"
                )
    return errors


def check_forbidden() -> list[str]:
    errors = []
    for md in markdown_files():
        rel_md = md.relative_to(ROOT)
        for lineno, line in enumerate(md.read_text().splitlines(), start=1):
            for pattern, why in FORBIDDEN_PATTERNS:
                if re.search(pattern, line):
                    errors.append(f"{rel_md}:{lineno}: forbidden pattern -- {why}")
    return errors


def main() -> int:
    errors = check_dangling() + check_identical() + check_forbidden()
    if errors:
        print("Script-reference gate FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    n_scripts = len(list(ROOT.glob("plugins/*/scripts/*")))
    print(
        f"Script-reference gate OK: {len(markdown_files())} markdown files scanned, "
        f"{n_scripts} plugin scripts, no dangling paths, copies identical."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
