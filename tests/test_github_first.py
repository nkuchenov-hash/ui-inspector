import unittest
from ci_summary import summarize
from rule_registry import sources

class GitHubFirstTests(unittest.TestCase):
    def test_summary_does_not_expose_raw_details(self):
        doc={"project":"PRIVATE_PROJECT","commit":"a"*40,"verdict":"BLOCK","checks":[
            {"id":"MOB-002","status":"FAIL","message":"secret","evidence":"https://private.example/token","scope":"private-route"},
            {"id":"unsafe<script>","status":"REVIEW","message":"secret"},
            {"id":"WEB.HTTP","status":"PASS","evidence":"private screenshot"}
        ]}
        summary=summarize(doc,scope="repository")
        for value in ("PRIVATE_PROJECT","secret","private.example","private-route","<script>","private screenshot"):
            self.assertNotIn(value,summary)
        self.assertIn("MOB-002",summary)
        self.assertIn("Repository-only",summary)
        self.assertIn("BLOCK",summary)
    def test_emil_complete_inventory(self):
        em=next(s for s in sources() if s["id"]=="emil")
        packages={n for names in em["profiles"].values() for n in names}
        self.assertEqual(len(packages),20)
        self.assertIn("learn-taste",packages)
        self.assertIn("animate-expo",packages)
        self.assertIn("gestures",packages)
    def test_static_copy_does_not_serve_hidden_files_or_symlinks(self):
        import tempfile
        from pathlib import Path
        from ci_static import copy_site
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"repo";root.mkdir();out=Path(d)/"site"
            (root/"index.html").write_text("<html>test</html>")
            (root/".env").write_text("PRIVATE")
            (root/"installer.exe").write_bytes(b"not a UI asset")
            (root/".git").mkdir();(root/".git/config").write_text("PRIVATE")
            outside=Path(d)/"outside";outside.write_text("PRIVATE")
            (root/"external").symlink_to(outside)
            copy_site(root,".",out)
            self.assertTrue((out/"index.html").is_file())
            self.assertFalse((out/".env").exists())
            self.assertFalse((out/"installer.exe").exists())
            self.assertFalse((out/".git").exists())
            self.assertFalse((out/"external").exists())
            with self.assertRaises(ValueError):copy_site(root,"..",out)
    def test_onboarding_is_reviewable_and_does_not_modify_project(self):
        import tempfile
        from pathlib import Path
        from onboard import proposal
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"repo";root.mkdir();out=Path(d)/"proposal"
            (root/"index.html").write_text("<html>test</html>")
            (root/"AGENTS.md").write_text("Existing instructions")
            cfg=proposal(root,out,"a"*40)
            self.assertEqual(cfg["platform"],"web")
            self.assertIn("mobile-native",cfg["required_skills"])
            self.assertEqual((root/"AGENTS.md").read_text(),"Existing instructions")
            self.assertFalse((root/"ui-inspector.json").exists())
            workflow=(out/".github/workflows/ui-inspector.yml").read_text()
            self.assertIn("@"+"a"*40,workflow)
            self.assertIn("enforce: false",workflow)
            self.assertTrue((out/"skill-recommendations.json").is_file())
            with self.assertRaises(ValueError):proposal(root,root/"proposal","a"*40)
            with self.assertRaises(ValueError):proposal(root,Path(d)/"bad","main")
    def test_static_audit_uses_actual_http_checkout_and_gate(self):
        import tempfile
        import json
        from pathlib import Path
        from ci_static import audit
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"repo";root.mkdir();out=Path(d)/"report"
            (root/"AGENTS.md").write_text("Rules")
            (root/"DESIGN.md").write_text("Design")
            (root/"index.html").write_text('<html lang="en"><title>Fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"><div style="width:900px">Fixture</div></html>')
            (root/"ui-inspector.json").write_text(json.dumps({"platform":"web","required_skills":[],"widths":[390],"routes":["/"]}))
            doc=audit(root,".",out)
            self.assertEqual(doc["verdict"],"BLOCK")
            self.assertTrue(any(c["id"]=="WEB.HTTP" and c["status"]=="PASS" for c in doc["checks"]))
            self.assertTrue(any(c["id"]=="MOB-002" and c["status"]=="FAIL" for c in doc["checks"]))
            self.assertTrue((out/"screen-0-390.png").exists())
if __name__=="__main__":unittest.main()
