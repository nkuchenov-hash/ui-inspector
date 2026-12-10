import unittest
from design_review import build_checklists, capture_design
from audit_results import result
from tempfile import TemporaryDirectory
from pathlib import Path

class DesignChecklistTests(unittest.TestCase):
    def test_missing_expert_review_is_not_a_pass(self):
        doc={"commit":"test","verdict":"BLOCK","checks":[result("DESIGN.HIERARCHY","NOT TESTED","Needs review","screen.png","record","advisory"),result("DESIGN.CLIP","REVIEW","Clipped label","screen.png","record","advisory")]}
        d=build_checklists(doc)
        self.assertEqual(d["design_verdict"],"REVIEW REQUIRED")
        self.assertTrue(any(x["skill"]=="apple-design" and x["status"]=="NOT TESTED" for x in d["skills"]))
        self.assertTrue(any(x["id"]=="DESIGN.CLIP" and x["findings"][0]["scope"]=="record" for x in d["improvements"]))
        self.assertTrue(any(x["skill"]=="impeccable" and x["status"]=="PARTIAL" for x in d["skills"]))

    def test_browser_geometry_and_motion(self):
        from playwright.sync_api import sync_playwright
        with TemporaryDirectory() as tmp,sync_playwright() as pw:
            b=pw.chromium.launch()
            p=b.new_page(viewport={"width":390,"height":700})
            p.set_content('<button style="width:100px;height:60px;transition:all 0.5s">A</button><button style="width:80px;height:80px">B</button>')
            rows=capture_design(p,"record",Path(tmp),"0-390",True,{"geometry_checks":[{"id":"PREF.SQUARE","selector":"button","kind":"square","tolerance":2}]})
            self.assertTrue(any(x["id"]=="PREF.SQUARE" and x["status"]=="FAIL" for x in rows))
            self.assertTrue(any(x["id"]=="DESIGN.MOTION" and x["status"]=="REVIEW" for x in rows))
            p.set_content('<button style="width:80px;height:80px">A</button>')
            rows=capture_design(p,"record",Path(tmp),"0-390",True,{"geometry_checks":[{"id":"PREF.SQUARE","selector":"button","kind":"square","tolerance":2}]})
            self.assertTrue(any(x["id"]=="PREF.SQUARE" and x["status"]=="PASS" for x in rows))
            b.close()

    def test_local_press_probe(self):
        from playwright.sync_api import sync_playwright
        with TemporaryDirectory() as tmp,sync_playwright() as pw:
            b=pw.chromium.launch()
            p=b.new_page(viewport={"width":800,"height":700})
            p.set_content('<style>button{width:100px;height:60px}button:active{background:blue}button:focus-visible{outline:2px solid red}@media(prefers-reduced-motion:reduce){button{transition:none}}</style><button onclick="document.body.dataset.clicked=1">Test</button>')
            rows=capture_design(p,"record",Path(tmp),"0-800",False,{"interaction_selector":"button"},allow_interactions=True)
            self.assertTrue(any(x["id"]=="DESIGN.PRESS" and x["status"]=="REVIEW" for x in rows))
            self.assertTrue(any(x["id"]=="DESIGN.REDUCED" and x["status"]=="PASS" for x in rows))
            self.assertIsNone(p.locator("body").get_attribute("data-clicked"))
            b.close()
