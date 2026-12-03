"""End-to-end panel test against a disposable local HTTP fixture."""
import http.cookiejar
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from app import create_server
from projects import add

class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        body=b'<!doctype html><html lang="en"><title>Fixture</title><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}#title{width:100%;white-space:nowrap}</style><div id="title">Short</div></html>'
        self.send_response(200);self.send_header("Content-Type","text/html");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)

class ScenarioPanelTests(unittest.TestCase):
    def test_explicit_panel_scenario_audit_and_lab_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"project";root.mkdir();home=Path(d)/"state"
            (root/"AGENTS.md").write_text("test rules")
            (root/"DESIGN.md").write_text("test design")
            (root/"ui-inspector.json").write_text(json.dumps({
                "platform":"web","required_skills":[],"routes":["/"],"widths":[390],
                "scenarios":[{"id":"long-title","kind":"long-text","route":"/","selector":"#title","text":"W"*400}]
            }))
            fixture=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
            add(home,"local",root,f"http://127.0.0.1:{fixture.server_port}")
            add(home,"remote",root,"https://example.invalid")
            panel,token=create_server(home,0)
            threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (fixture,panel)]
            for t in threads:t.start()
            base=f"http://127.0.0.1:{panel.server_port}"
            client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            try:
                page=client.open(base+"/start?token="+token,timeout=5).read().decode()
                self.assertEqual(page.count("Run local scenarios"),1)
                def post(id):
                    data=urllib.parse.urlencode({"id":id,"csrf":token,"scenarios":"1"}).encode()
                    return client.open(urllib.request.Request(base+"/audit",data=data,headers={"Origin":base}),timeout=5)
                with self.assertRaises(urllib.error.HTTPError) as err:post("remote")
                self.assertEqual(err.exception.code,400)
                post("local").close()
                deadline=time.monotonic()+60
                reports=[]
                while time.monotonic()<deadline:
                    reports=list((home/"reports"/"local").glob("*/report.json"))
                    if reports and (reports[0].parent/"index.html").is_file():break
                    time.sleep(.2)
                self.assertTrue(reports,"No scenario audit report was produced")
                doc=json.loads(reports[0].read_text())
                result=next(row for row in doc["checks"] if row["id"]=="UX.STRESS")
                self.assertEqual(result["status"],"FAIL",result)
                lab=client.open(base+"/lab",timeout=5).read().decode()
                self.assertIn("Interaction scenarios",lab)
                self.assertIn("long-title",lab)
                self.assertIn("Scenario measurement JSON",lab)
                trace,image=result["evidence"].split(" | ")
                path="/reports/local/"+reports[0].parent.name+"/"+trace
                data=json.loads(client.open(base+path,timeout=5).read())
                self.assertGreater(data["after"]["pageOverflow"],data["before"]["pageOverflow"])
            finally:
                for s in (panel,fixture):s.shutdown();s.server_close()
                for t in threads:t.join()

if __name__=="__main__":unittest.main()
