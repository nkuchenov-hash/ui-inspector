import tempfile,unittest,sys,threading,urllib.request,urllib.error,http.cookiejar
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from projects import add,audit,dashboard,load
from app import create_server
class ProjectTests(unittest.TestCase):
 def test_registry_and_history(self):
  with tempfile.TemporaryDirectory() as d:
   home=Path(d)/'state';root=Path(d)/'project';root.mkdir()
   (root/'index.html').write_text('<html></html>')
   (root/'AGENTS.md').write_text('rules');(root/'DESIGN.md').write_text('design')
   (root/'ui-inspector.json').write_text('{"required_skills":[]}')
   self.assertEqual(add(home,'demo',root)['platform'],'web')
   with self.assertRaises(ValueError):add(home,'../oops',root)
   with self.assertRaises(ValueError):add(home,'demo',root)
   doc,out=audit(home,'demo');self.assertEqual(doc['verdict'],'INCOMPLETE')
   self.assertTrue((out/'report.json').is_file())
   self.assertIn('demo',dashboard(home).read_text())
   self.assertIn('INCOMPLETE',dashboard(home).read_text())
 def test_loopback_auth(self):
  with tempfile.TemporaryDirectory() as d:
   srv,token=create_server(Path(d),0);t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
   base=f'http://127.0.0.1:{srv.server_port}'
   try:
    self.assertEqual(urllib.request.urlopen(base+'/healthz').read(),b'{"status":"ok"}')
    with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(base+'/')
    self.assertEqual(e.exception.code,403)
    client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    self.assertIn('UI Inspector',client.open(base+'/start?token='+token).read().decode())
    self.assertIn('No projects',client.open(base+'/history').read().decode())
    req=urllib.request.Request(base+'/add',data=b'id=demo&path=.',method='POST',headers={'Origin':'https://example.com'})
    with self.assertRaises(urllib.error.HTTPError) as e:client.open(req)
    self.assertEqual(e.exception.code,403)
   finally:srv.shutdown();srv.server_close();t.join()
if __name__=='__main__':unittest.main()
