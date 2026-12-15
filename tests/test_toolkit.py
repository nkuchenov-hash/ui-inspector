import json
import tempfile
import unittest
from pathlib import Path
from toolkit import lighthouse_rows,storybook_routes,maestro_rows
from audit_results import release_gate
from ci_static import audit

class ToolkitTests(unittest.TestCase):
    def test_lighthouse_thresholds(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"lighthouse-report.json"
            f.write_text(json.dumps({"categories":{"performance":{"score":0.65},"accessibility":{"score":1},"seo":{"score":0.9}}}))
            rows=lighthouse_rows(f,thresholds={"performance":0.8,"accessibility":0.9})
            self.assertEqual([r["status"] for r in rows],["FAIL","PASS","NOT TESTED","REVIEW"])
            self.assertEqual(release_gate(rows,["LH.PERFORMANCE"])[0],"BLOCK")
    def test_maestro_report(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"maestro-report.xml"
            f.write_text('<testsuite><testcase name="pass"/><testcase name="failure"><failure/></testcase><testcase name="skip"><skipped/></testcase></testsuite>')
            self.assertEqual([r["status"] for r in maestro_rows(f)],["REVIEW","FAIL","NOT TESTED"])
            f.write_text('<!DOCTYPE root [<!ENTITY x "unsafe">]><testsuite/>')
            with self.assertRaises(ValueError):maestro_rows(f)
    def test_storybook_routes_and_actual_browser_preview(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"site";root.mkdir()
            (root/"index.html").write_text("<html>Index</html>")
            (root/"iframe.html").write_text('<html lang="en"><title>Story</title><meta name="viewport" content="width=device-width,initial-scale=1"><div id="storybook-root"><button>Test</button></div></html>')
            (root/"index.json").write_text(json.dumps({"v":5,"entries":{"button--default":{"id":"button--default","type":"story"},"button--docs":{"id":"button--docs","type":"docs"}}}))
            (root/"ui-inspector.json").write_text(json.dumps({"routes":["/"],"widths":[390],"required_skills":[]}))
            self.assertEqual(storybook_routes(root),["/iframe.html?id=button--default&viewMode=story"])
            doc=audit(root,".",Path(d)/"out",storybook=True)
            self.assertEqual(next(r for r in doc["checks"] if r["id"]=="STORY.RENDER")["status"],"PASS")
    def test_every_pinned_skill_has_scoped_mapping(self):
        from rule_registry import sources,skill_matrix,guidelines
        expected={n for s in sources() if s.get("installable") for names in s["profiles"].values() for n in names}
        matrix=skill_matrix()
        self.assertEqual(len(matrix),len(expected))
        self.assertEqual({r["name"] for r in matrix},expected)
        rule_ids={r["id"] for r in guidelines()}
        for entry in matrix:
            self.assertTrue(entry["scope"])
            self.assertTrue(set(entry["related_checks"]+entry["review_checks"])<=rule_ids)
    def test_combined_skill_and_work_design_checklist(self):
        from design_review import build_checklists
        from audit_results import result
        doc={"commit":"test","platform":"web","verdict":"BLOCK","checks":[
            result("LH.PERFORMANCE","FAIL","Below threshold","lighthouse-report.json","fixture","advisory"),
            result("DESIGN.CLIP","REVIEW","Inspect clipping","screen-0-390.png","fixture","advisory")
        ]}
        checklist=build_checklists(doc)
        row=next(x for x in checklist["skills"] if x["skill"]=="animation-performance")
        self.assertIn("LH.PERFORMANCE",row["rules"])
        self.assertEqual(row["status"],"PARTIAL")
        self.assertTrue(any(x["id"]=="DESIGN.CLIP" for x in checklist["improvements"]))
        self.assertEqual(checklist["design_verdict"],"REVIEW REQUIRED")
if __name__=="__main__":unittest.main()
