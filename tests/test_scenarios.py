import json
import tempfile
import unittest
from pathlib import Path
from inspector import browser
from scenarios import validate

FIXTURE="""<!doctype html><html lang="en"><title>Scenarios</title><meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0} #title{width:100%;white-space:nowrap} #wrap{overflow-wrap:anywhere;width:100%} #scroll{height:240px;overflow-y:auto;touch-action:pan-y} #scroll div{height:1200px}</style>
<div id="title">Short</div><div id="wrap">Short</div><div id="scroll"><div>Scroll fixture</div></div></html>"""

class ScenarioTests(unittest.TestCase):
    def config(self):
        return {"widths":[390],"routes":["/"],"scenarios":[
            {"id":"broken","kind":"long-text","route":"/","selector":"#title","text":"X"*300},
            {"id":"wrap","kind":"long-text","route":"/","selector":"#wrap","text":"X"*300},
            {"id":"empty","kind":"empty-text","route":"/","selector":"#title"},
            {"id":"swipe","kind":"touch-scroll","route":"/","selector":"#scroll","minimum_scroll":30}
        ]}
    def test_explicit_opt_in_and_remote_denial(self):
        with tempfile.TemporaryDirectory() as d:
            rows=browser(None,self.config(),Path(d),fixture=FIXTURE)
            self.assertTrue(any(r["id"]=="UX.STRESS" and r["status"]=="NOT TESTED" for r in rows))
            with self.assertRaises(ValueError):
                browser("https://example.invalid",self.config(),Path(d),allow_scenarios=True)
        with self.assertRaises(ValueError):validate([{"id":"bad","kind":"arbitrary-script"}])
    def test_stress_and_touch_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            rows=browser(None,self.config(),path,fixture=FIXTURE,allow_scenarios=True)
            checks={r["scope"].split(" / ")[-1]:r for r in rows if r["id"]=="UX.STRESS"}
            self.assertEqual(checks["broken"]["status"],"FAIL",rows)
            self.assertEqual(checks["wrap"]["status"],"PASS",rows)
            self.assertEqual(checks["empty"]["status"],"PASS",rows)
            gesture=next(r for r in rows if r["id"]=="WEB.GESTURES")
            self.assertEqual(gesture["status"],"PASS",rows)
            self.assertIn("swipe",gesture["scope"])
            motion=next(r for r in rows if r["id"]=="WEB.MOTION")
            self.assertEqual(motion["status"],"REVIEW",rows)
            trace,image=gesture["evidence"].split(" | ")
            data=json.loads((path/trace).read_text())
            self.assertGreaterEqual(data["delta"],30)
            self.assertGreaterEqual(len(data["frame_intervals_ms"]),5)
            self.assertTrue((path/image).is_file())

if __name__=="__main__":unittest.main()
