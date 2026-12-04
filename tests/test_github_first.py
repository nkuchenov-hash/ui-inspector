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
if __name__=="__main__":unittest.main()
