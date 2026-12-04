"""Verify the authenticated local AI review flow without a real model or secrets."""
import http.cookiejar
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from app import create_server
from projects import add
from review_storage import read_review,provider_config

class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        self.server.payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        result={"findings":[{"rule":"UX.HIERARCHY","observation":"Two competing actions","suggestion":"Choose one primary action"}]}
        body=json.dumps({"choices":[{"message":{"content":json.dumps(result)}}]}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)

class ReviewPanelTests(unittest.TestCase):
    def test_remote_provider_not_enabled_in_panel(self):
        with patch.dict(os.environ,{"UI_INSPECTOR_REVIEW_ENDPOINT":"https://provider.example/v1","UI_INSPECTOR_REVIEW_MODEL":"model"}):
            self.assertIsNone(provider_config())
    def test_saved_review_does_not_change_release_gate(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)/"state";root=Path(d)/"project";root.mkdir()
            add(home,"demo",root)
            run="20261204T000000Z-00000001";directory=home/"reports"/"demo"/run
            directory.mkdir(parents=True);image="screen-0-390.png"
            Image.new("RGB",(20,20),"white").save(directory/image)
            raw={"commit":"test","verdict":"BLOCK","checks":[{"id":"WEB.HTTP","status":"PASS","evidence":image,"scope":"/ @ 390px","message":"HTTP 200"}]}
            (directory/"report.json").write_text(json.dumps(raw))
            model=ThreadingHTTPServer(("127.0.0.1",0),Provider)
            with patch.dict(os.environ,{"UI_INSPECTOR_REVIEW_ENDPOINT":f"http://127.0.0.1:{model.server_port}/v1","UI_INSPECTOR_REVIEW_MODEL":"fixture-model","UI_INSPECTOR_REVIEW_KEY":""}):
                panel,token=create_server(home,0)
            threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (model,panel)]
            for thread in threads:thread.start()
            base=f"http://127.0.0.1:{panel.server_port}"
            client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            try:
                client.open(base+"/start?token="+token,timeout=5).close()
                self.assertIn("Run local AI review",client.open(base+"/lab",timeout=5).read().decode())
                data=urllib.parse.urlencode({"id":"demo","run":run,"capture":image,"csrf":token,"context":"Approved test context"}).encode()
                client.open(urllib.request.Request(base+"/review",data=data,headers={"Origin":base}),timeout=5).close()
                deadline=time.monotonic()+15;doc=None
                while time.monotonic()<deadline:
                    doc=read_review(directory,image)
                    if doc:break
                    time.sleep(.1)
                self.assertIsNotNone(doc)
                self.assertEqual(doc["status"],"REVIEW")
                self.assertIn("Two competing actions",client.open(base+"/lab",timeout=5).read().decode())
                self.assertEqual(json.loads((directory/"report.json").read_text()),raw)
                self.assertIn("Approved test context",model.payload["messages"][1]["content"][0]["text"])
                Image.new("RGB",(20,20),"black").save(directory/image)
                self.assertIsNone(read_review(directory,image))
            finally:
                for s in (panel,model):s.shutdown();s.server_close()
                for thread in threads:thread.join()

if __name__=="__main__":unittest.main()
