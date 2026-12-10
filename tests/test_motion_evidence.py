import unittest
from motion_evidence import capture_motion
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
class MotionEvidenceTests(unittest.TestCase):
    def test_motion_evidence(self):
        with TemporaryDirectory() as tmp,sync_playwright() as pw:
            b=pw.chromium.launch();page=b.new_page(viewport={"width":800,"height":600})
            page.set_content('<style>button{width:120px;height:60px}button:active{background:blue}</style><button onclick="document.body.dataset.clicked=1">Test</button>')
            cfg={"motion_evidence":[{"id":"test","routes":["/"],"widths":[800],"selector":"button"}]}
            rows=capture_motion(page,"/ @ 800px",Path(tmp),"0-800",cfg,True)
            self.assertEqual(rows[0]["status"],"REVIEW")
            self.assertTrue((Path(tmp)/"motion-0-800-test.png").is_file())
            self.assertIsNone(page.locator("body").get_attribute("data-clicked"))
            self.assertEqual(capture_motion(page,"/ @ 800px",Path(tmp),"1-800",cfg,False)[0]["status"],"NOT TESTED")
            b.close()
