"""Load versioned rule and source data shipped with the inspector."""
import json
from pathlib import Path

DIRECTORY = Path(__file__).parent / "registry"


def records(file_name, key):
    with (DIRECTORY / file_name).open(encoding="utf-8") as handle:
        return json.load(handle)[key]


def guidelines():
    return records("catalog.json", "rules")


def sources():
    return records("sources.json", "sources")


def annotate(rows, configured_design_ids):
    rules = {rule["id"]: rule for rule in guidelines()}
    for row in rows:
        rule_id = row["id"]
        rule = rules.get(rule_id) or rules.get(rule_id.split(".", 1)[0] + ".*")
        if rule is None and rule_id in configured_design_ids:
            rule = rules["DESIGN.TOKENS"]
        if rule is not None:
            row["rule"] = {key: rule[key] for key in ("id", "source", "version", "category", "remediation")}


def skill_matrix():
    return records("skill-matrix.json", "skills")
