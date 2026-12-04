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

    def test_motion_samples_and_large_list(self):
        fixture="""<html lang="en"><title>Motion</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>
        #moving{width:30px;height:30px;background:red;animation:move 0.8s linear infinite alternate}
        @keyframes move{to{transform:translateX(60px)}}
        #list{display:flex;width:100%;margin:0;padding:0;list-style:none}#list li{flex:0 0 70px}
        </style><div id="moving"></div><ul id="list"><li>Item</li></ul></html>"""
        cfg={"widths":[390],"routes":["/"],"scenarios":[
            {"id":"motion","kind":"observe-motion","route":"/","selector":"#moving","duration_ms":500},
            {"id":"list","kind":"large-list","route":"/","selector":"#list","count":20}]}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            rows=browser(None,cfg,root,fixture=fixture,allow_scenarios=True)
            motion=next(r for r in rows if r["id"]=="WEB.MOTION")
            self.assertEqual(motion["status"],"REVIEW",rows)
            trace=json.loads((root/motion["evidence"].split(" | ")[0]).read_text())
            self.assertGreater(trace["moving_frames"],0)
            self.assertGreater(len(trace["frames"]),5)
            stress=next(r for r in rows if r["id"]=="UX.STRESS")
            self.assertEqual(stress["status"],"FAIL",rows)
            trace=json.loads((root/stress["evidence"].split(" | ")[0]).read_text())
            self.assertEqual(trace["after"]["items"],21)
        with self.assertRaises(ValueError):validate([{"id":"invalid","kind":"large-list","route":"/","selector":"#list","count":201}])
    def test_real_local_loading_and_error_states(self):
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        from threading import Thread
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                if self.path=="/data":
                    body=b'{"ok":true}';kind="application/json"
                else:
                    body=b"""<html lang="en"><title>State</title><meta name="viewport" content="width=device-width,initial-scale=1"><p id="loading">Loading</p><p id="error" hidden>Error</p><script>fetch('/data').then(r=>{if(!r.ok)throw Error('http');document.querySelector('#loading').hidden=true}).catch(()=>{document.querySelector('#loading').hidden=true;document.querySelector('#error').hidden=false})</script></html>""";kind="text/html"
                self.send_response(200);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        with tempfile.TemporaryDirectory() as d, ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                cfg={"widths":[390],"routes":["/"],"scenarios":[
                    {"id":"loading","kind":"loading-state","route":"/","request_path":"/data","selector":"#loading","timeout_ms":1500},
                    {"id":"error","kind":"error-state","route":"/","request_path":"/data","selector":"#error","timeout_ms":1500},
                    {"id":"missing","kind":"error-state","route":"/","request_path":"/data","selector":"#missing","timeout_ms":500}]}
                rows=browser(f"http://127.0.0.1:{server.server_port}",cfg,Path(d),allow_scenarios=True)
                checks={r["scope"].split(" / ")[-1]:r["status"] for r in rows if r["id"]=="UX.STRESS"}
                self.assertEqual(checks,{"loading":"PASS","error":"PASS","missing":"FAIL"},rows)
            finally:server.shutdown();thread.join()
        with self.assertRaises(ValueError):validate([{"id":"unsafe","kind":"error-state","route":"/","request_path":"//external.example","selector":"#error"}])
if __name__=="__main__":unittest.main()
