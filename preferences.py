"""Persist approved global and project-specific design decisions for local audits."""

import argparse
import json
import re
import tempfile
from pathlib import Path

ALLOWED_PROPERTIES = {
    "font-family", "font-size", "font-weight", "line-height", "letter-spacing",
    "color", "background-color", "padding", "gap", "border-radius", "min-height",
    "width", "height", "outline-width",
}
KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


def approved_decision(decision):
    rule_id = decision.get("id")
    if not isinstance(rule_id, str) or not KEY.fullmatch(rule_id):
        raise ValueError("Invalid preference ID")
    for field in ("description", "reason"):
        if not isinstance(decision.get(field), str) or not decision[field].strip():
            raise ValueError(f"{field} is required")
    check = decision.get("check")
    if check is not None:
        if not isinstance(check, dict) or check.get("property") not in ALLOWED_PROPERTIES:
            raise ValueError("Choose a supported computed CSS property")
        if not isinstance(check.get("selector"), str) or not check["selector"].strip():
            raise ValueError("A browser selector is required")
        expected = check.get("expected")
        values = expected if isinstance(expected, list) else [expected]
        if not values or any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("Expected CSS values must be nonempty strings")
    return {key: decision[key] for key in ("id", "description", "reason", "check") if key in decision}


def preference_path(home, project):
    if project is not None and not KEY.fullmatch(project):
        raise ValueError("Invalid project ID")
    return home / "preferences" / ((project or "_global") + ".json")


def load(home, project=None):
    path = preference_path(home, project)
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def record(home, project, decision):
    approved = approved_decision(decision)
    path = preference_path(home, project)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    decisions = load(home, project)
    decisions[approved["id"]] = approved
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(decisions, handle, ensure_ascii=False, indent=2)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return approved


def for_audit(home, project, project_contract):
    decisions = {**load(home), **load(home, project)}
    explicit_targets = {(check.get("selector"), check.get("property")) for check in project_contract}
    checks = []
    for decision in decisions.values():
        check = decision.get("check")
        if check and (check["selector"], check["property"]) not in explicit_targets:
            checks.append({**check, "id": "PREF." + decision["id"]})
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decision", type=Path)
    parser.add_argument("--home", type=Path, default=Path.home() / ".ui-inspector")
    parser.add_argument("--project", help="Omit to save a global decision")
    parser.add_argument("--approve", action="store_true", required=True)
    args = parser.parse_args()
    saved = record(args.home, args.project, json.loads(args.decision.read_text(encoding="utf-8")))
    print(json.dumps(saved, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
