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

    def test_scoped_preferences_respect_explicit_project_contract(self):
        from preferences import for_audit, record
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            decision = {
                "id": "spacing", "description": "Use the regular button gap", "reason": "Approved density",
                "check": {"selector": ".button", "property": "gap", "expected": "8px"},
            }
            record(home, None, decision)
            project_check = {**decision["check"], "expected": "12px"}
            record(home, "alpha", {**decision, "check": project_check})
            self.assertEqual(for_audit(home, "beta", [])[0]["expected"], "8px")
            self.assertEqual(for_audit(home, "alpha", [])[0]["expected"], "12px")
            self.assertEqual(for_audit(home, "alpha", [project_check]), [])

    def test_browser_profiles_apply_actual_media_settings(self):
        html = ("""<html lang="en"><title>Profile</title><meta name="viewport" content="width=device-width">
                <style>@media (prefers-color-scheme: dark) {body{color:rgb(200, 200, 200)}}</style>
                <p>Profile test</p></html>""")
        cfg = {"widths": [390], "browser_profiles": ["mobile-dark"],
               "design_checks": [{"id": "test.dark", "selector": "body", "property": "color",
                                  "expected": "rgb(200, 200, 200)"}]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            rows = browser(None, cfg, path, fixture=html)
            matches = [row for row in rows if row["id"] == "test.dark"]
            self.assertEqual([row["status"] for row in matches], ["FAIL", "PASS"], matches)
            self.assertTrue((path / "screen-0-390-mobile-dark.png").is_file())

    def test_ai_provider_http_contract_attaches_png_evidence(self):
        from ai_review import review
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from PIL import Image

        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                answer = {"findings": [{"rule": "UX.HIERARCHY", "observation": "Two primary actions",
                                        "suggestion": "Use a secondary action style"}]}
                response = json.dumps({"choices": [{"message": {"content": json.dumps(answer)}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

        with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            path = Path(temp)
            image = "screen-0-390.png"
            Image.new("RGB", (20, 20), "white").save(path / image)
            (path / "report.json").write_text(json.dumps({"commit": "abc", "checks": [
                result("WEB.HTTP", "PASS", "HTTP 200", image, "/ @ 390px"),
            ]}))
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                doc = review(path, image, f"http://127.0.0.1:{server.server_port}/v1", "test-provider")
            finally:
                server.shutdown()
                worker.join()
            self.assertEqual(doc["checks"][0]["status"], "REVIEW")
            self.assertEqual(doc["checks"][0]["evidence"], image)
            payload = requests[0]["messages"][1]["content"][1]["image_url"]["url"]
            self.assertTrue(payload.startswith("data:image/png;base64,"))

    def test_ai_endpoint_requires_explicit_remote_opt_in(self):
        with self.assertRaises(ValueError):
            endpoint_url("https://provider.example/v1", False)
        self.assertEqual(endpoint_url("http://127.0.0.1:8080/v1", False),
                         "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(endpoint_url("https://provider.example/v1", True),
                         "https://provider.example/v1/chat/completions")


if __name__ == "__main__":
    unittest.main()
