"""Run axe-core in the same Playwright page used for screenshot evidence."""

import json
from functools import lru_cache
from pathlib import Path

from audit_results import result

AXE = Path(__file__).parent / "node_modules" / "axe-core" / "axe.min.js"
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


@lru_cache(maxsize=1)
def axe_source():
    return AXE.read_text(encoding="utf-8")


def scan(page, scope, out, stem):
    severity = "critical"
    if not AXE.is_file():
        return result("A11Y.AXE", "NOT TESTED", "Install the pinned axe-core dependency with npm ci.",
                      scope=scope, severity=severity)
    try:
        page.evaluate("() => {\n" + axe_source() + "\n}")
        data = page.evaluate(
            "(tags) => axe.run({runOnly: {type: 'tag', values: tags}})", TAGS
        )
        evidence = {
            "engine": data["testEngine"], "tags": TAGS, "passes": len(data["passes"]),
            "inapplicable": len(data["inapplicable"]),
        }
        for kind in ("violations", "incomplete"):
            evidence[kind] = [
                {
                    "id": entry["id"], "impact": entry["impact"], "help": entry["help"],
                    "help_url": entry["helpUrl"], "node_count": len(entry["nodes"]),
                    "targets": [node["target"] for node in entry["nodes"][:50]],
                }
                for entry in data[kind]
            ]
    except Exception as exc:
        return result("A11Y.AXE", "NOT TESTED", f"axe-core scan failed: {type(exc).__name__}",
                      scope=scope, severity=severity)
    ref = f"axe-{stem}.json"
    (out / ref).write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    violations, incomplete = len(evidence["violations"]), len(evidence["incomplete"])
    status = "FAIL" if violations else "REVIEW" if incomplete else "PASS" if evidence["passes"] else "NOT TESTED"
    return result("A11Y.AXE", status, f"{violations} violated rules, {incomplete} require review, "
                  f"{evidence['passes']} passed.", ref, scope, severity)
