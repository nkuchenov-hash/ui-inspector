import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from vibe_catalog import catalog, build_coverage, entries, capture, RULES

class CatalogTests(unittest.TestCase):
    def test_inventory_and_no_fake_coverage(self):
        c=catalog()
        self.assertEqual(len(c["families"]),16)
        self.assertEqual(len(list(entries(c))),101)
        report={"platform":"web","checks":[{"id":"VIBE.TYPE","status":"PASS","evidence":"screen.png","scope":"/"}]}
        with TemporaryDirectory() as tmp:
            d=build_coverage(report,{"catalog_capabilities":["russian-copy"]},tmp)
            self.assertEqual(d["summary"]["loaded_documents"],0)
            self.assertNotIn("PARTIAL",d["summary"]["status_counts"])
            units={f["id"]+"/"+s["name"]:s for f in d["families"] for s in f["skills"]}
            self.assertEqual(units["design-taste/taste-typography"]["status"],"NOT AVAILABLE")
            self.assertEqual(units["img2threejs/img2threejs"]["status"],"N/A")
            self.assertEqual(units["deslop/sasha"]["status"],"NOT AVAILABLE")
    def test_actual_browser_probes(self):
        from playwright.sync_api import sync_playwright
        with TemporaryDirectory() as tmp,sync_playwright() as pw:
            b=pw.chromium.launch()
            p=b.new_page(viewport={"width":800,"height":600})
            p.set_content('<html lang="ru"><head><title>Test</title></head><body><main><button style="font-size:10px;transition:all .4s">Сохранить!</button><button>В приложение</button><button style="width:60px;height:40px"></button><input value="private-value"></main></body></html>')
            rows=capture(p,"/",Path(tmp),"0-800",{"catalog_root_selector":"main"})
            states={r["id"]:r["status"] for r in rows}
            for r in ("VIBE.TYPE","VIBE.MOTION","VIBE.LABEL","VIBE.COPY"):self.assertEqual(states[r],"REVIEW")
            self.assertEqual(states["VIBE.META"],"PASS")
            content=(Path(tmp)/"vibe-0-800.json").read_text()
            self.assertNotIn("private-value",content)
            rows=capture(p,"/",Path(tmp),"1-800",{"catalog_root_selector":"#missing"})
            self.assertTrue(all(r["status"]=="NOT TESTED" for r in rows))
            b.close()
