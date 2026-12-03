import base64
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from PIL import Image
from inspector import run
from native_audit import snapshot,session_url

class Driver(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        self.server.requests.append(self.path)
        suffix=self.path.split("/session/test-session/",1)[-1]
        image=io.BytesIO();Image.new("RGB",(20,30),"white").save(image,format="PNG")
        values={"appium/context":self.server.context,"appium/capabilities":{"capabilities":{"platformName":"Android","appium:automationName":"UiAutomator2","appium:udid":"private-id"}},"window/rect":{"x":0,"y":0,"width":20,"height":30},"screenshot":base64.b64encode(image.getvalue()).decode(),"source":"<hierarchy><node /></hierarchy>"}
        if suffix not in values:self.send_error(404);return
        body=json.dumps({"value":values[suffix]}).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)

class NativeTests(unittest.TestCase):
    def test_native_snapshot_report_and_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"project";root.mkdir();out=Path(d)/"report"
            (root/"AGENTS.md").write_text("rules");(root/"DESIGN.md").write_text("design")
            with ThreadingHTTPServer(("127.0.0.1",0),Driver) as server:
                server.context="NATIVE_APP";server.requests=[]
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                endpoint=f"http://127.0.0.1:{server.server_port}"
                try:
                    doc=run(root,{"platform":"native"},None,out,native_session={"endpoint":endpoint,"session":"test-session"})
                    self.assertEqual(doc["verdict"],"INCOMPLETE")
                    self.assertTrue(any(r["id"]=="NATIVE.CAPTURE" and r["status"]=="PASS" for r in doc["checks"]),doc)
                    self.assertFalse(any(p.endswith("/source") for p in server.requests))
                    self.assertTrue((out/"native-screen.png").is_file())
                    self.assertIn('href="native-screen.png"',(out/"index.html").read_text())
                    self.assertNotIn("private-id",(out/"native-metadata.json").read_text())
                    rows=snapshot(endpoint,"test-session",Path(d)/"hierarchy",True)
                    self.assertTrue(any(r["id"]=="NATIVE.HIERARCHY" and r["status"]=="PASS" for r in rows),rows)
                    server.context="WEBVIEW_app"
                    rows=snapshot(endpoint,"test-session",Path(d)/"webview")
                    self.assertTrue(any(r["id"]=="NATIVE.CAPTURE" and r["status"]=="NOT TESTED" for r in rows))
                    self.assertFalse((Path(d)/"webview/native-screen.png").exists())
                finally:server.shutdown();thread.join()
    def test_endpoint_and_session_boundary(self):
        for endpoint,session in [("https://example.com","test"),("http://127.0.0.1","../other"),("http://127.0.0.1/a/../b","test")]:
            with self.subTest(endpoint=endpoint,session=session),self.assertRaises(ValueError):session_url(endpoint,session)
if __name__=="__main__":unittest.main()
