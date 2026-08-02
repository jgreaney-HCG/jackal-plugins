#!/usr/bin/env python3
"""Validate YAML frontmatter on every command, agent, and skill file.

Checks: frontmatter block present and parses as YAML; required keys present
and non-empty. Does not validate description content quality -- that's a
review-time judgment, not a CI-time one.
"""

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML not installed -- CI installs it via pip. For local runs: pip install pyyaml")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)

CHECKS = [
    ("commands/*.md", ["description"]),
    ("agents/*.md", ["name", "description"]),
    ("skills/*/SKILL.md", ["name", "description"]),
]


def check_file(path: Path, required: list[str]) -> list[str]:
    text = path.read_text()
    match = FRONTMATTER_RE.match(text)
    rel = path.relative_to(ROOT)
    if not match:
        return [f"{rel}: no YAML frontmatter block (must start with '---')"]

    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as e:
        return [f"{rel}: frontmatter is not valid YAML ({e})"]

    if not isinstance(data, dict):
        return [f"{rel}: frontmatter did not parse to a mapping"]

    errors = []
    for key in required:
        value = data.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"{rel}: missing or empty required frontmatter key '{key}'")

    name = data.get("name")
    if name and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(name)):
        errors.append(f"{rel}: name '{name}' is not kebab-case")

    errors.extend(check_effort(rel, data))

    return errors


VALID_EFFORTS = ("low", "medium", "high", "ultracode")


def check_effort(rel: Path, data: dict) -> list[str]:
    """Reasoning effort must be declared where it costs money to omit.

    Agent `effort:` frontmatter overrides the user's baseline. With no `effort:`
    at all, every Opus agent silently reasons at whatever the user's `/effort`
    happens to be -- so the deepest-reasoning agents were running at medium and
    nothing said so. Requiring the declaration closes that omission class
    mechanically rather than by memory, the same way the `model:` discipline did
    after the earlier cost incident.
    """
    errors: list[str] = []
    model = data.get("model")
    effort = data.get("effort")

    if effort is not None and effort not in VALID_EFFORTS:
        errors.append(
            f"{rel}: effort '{effort}' is not one of {', '.join(VALID_EFFORTS)}"
        )

    if model == "opus" and effort is None:
        errors.append(
            f"{rel}: model 'opus' requires an explicit 'effort:' "
            "(without it the agent inherits the user's baseline silently)"
        )

    # `ultracode` maps to xhigh and is not offered on models that cannot run it.
    if effort == "ultracode" and model != "opus":
        errors.append(
            f"{rel}: effort 'ultracode' requires model 'opus' (got {model!r})"
        )

    return errors


def main() -> int:
    all_errors = []
    for pattern, required in CHECKS:
        for path in sorted(ROOT.glob(f"plugins/*/{pattern}")):
            all_errors.extend(check_file(path, required))

    if all_errors:
        print("Frontmatter lint FAILED:")
        for e in all_errors:
            print(f"  - {e}")
        return 1

    total = sum(len(list(ROOT.glob(f"plugins/*/{p}"))) for p, _ in CHECKS)
    print(f"Frontmatter lint OK: {total} files checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
