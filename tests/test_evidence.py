import json
import tempfile
import unittest
from pathlib import Path

from ai_review import endpoint_url
from audit_results import release_gate, result
from browser_metrics import largest_window
from github_projects import repository_name
from inspector import browser


class EvidenceTests(unittest.TestCase):
    def test_release_gate_blocks_missing_evidence_and_reviews(self):
        rows = [result("missing", "PASS", "Claim"), result("manual", "REVIEW", "Check", "trace"),
                result("visual", "N/A", "Outside scope", "Web only")]
        verdict, details = release_gate(rows, ["not-emitted", "manual"])
        self.assertEqual(verdict, "INCOMPLETE")
        self.assertEqual([r["id"] for r in details["incomplete"]], ["missing", "manual", "not-emitted"])
        rows.append(result("critical", "FAIL", "Violation", "trace", severity="critical"))
        self.assertEqual(release_gate(rows, [])[0], "BLOCK")

    def test_axe_detects_unnamed_button(self):
        html = ('<html lang="en"><title>Fixture</title><meta name="viewport" content="width=device-width">'
                '<button id="submit"></button></html>')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            rows = browser(None, {"widths": [390]}, path, fixture=html)
            axe = next(row for row in rows if row["id"] == "A11Y.AXE")
            self.assertEqual(axe["status"], "FAIL", axe)
            evidence = json.loads((path / axe["evidence"]).read_text())
            self.assertTrue(any(v["id"] == "button-name" and ["#submit"] in v["targets"]
                                for v in evidence["violations"]), evidence)

    def test_layout_shift_bursts(self):
        events = [{"time": time, "value": value}
                  for time, value in [(0, 0.02), (999, 0.04), (1999, 0.05), (2100, 0.03)]]
        self.assertAlmostEqual(largest_window(events), 0.08)
        self.assertAlmostEqual(largest_window([{"time": i * 900, "value": 0.01} for i in range(8)]), 0.06)

    def test_repository_url_validation(self):
        self.assertEqual(repository_name("https://github.com/owner/name.git"), "owner/name")
        for value in ("https://user@github.com/owner/name", "https://example.com/owner/name", "owner/.."):
            with self.subTest(value=value), self.assertRaises(ValueError):
                repository_name(value)

    def test_ai_endpoint_requires_explicit_remote_opt_in(self):
        with self.assertRaises(ValueError):
            endpoint_url("https://provider.example/v1", False)
        self.assertEqual(endpoint_url("http://127.0.0.1:8080/v1", False),
                         "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(endpoint_url("https://provider.example/v1", True),
                         "https://provider.example/v1/chat/completions")


if __name__ == "__main__":
    unittest.main()
