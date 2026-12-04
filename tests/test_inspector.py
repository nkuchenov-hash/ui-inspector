import tempfile,unittest,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inspector import repository,run,browser
class InspectorTests(unittest.TestCase):
 def test_missing_and_present(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);cfg={'platform':'web','required_skills':['mobile-native']}
   _,r=repository(p,cfg);self.assertEqual(sum(x['status']=='FAIL' for x in r),3)
   (p/'AGENTS.md').write_text('mobile-native');(p/'DESIGN.md').write_text('design')
   s=p/'.agents/skills/mobile-native';s.mkdir(parents=True);(s/'SKILL.md').write_text('skill')
   _,r=repository(p,cfg);self.assertFalse(any(x['status']=='FAIL' for x in r));self.assertTrue(any(x['id']=='AI.USAGE' and x['status']=='NOT TESTED' for x in r))
   cfg['skill_hashes']={'mobile-native':'wrong'}
   _,r=repository(p,cfg);self.assertTrue(any(x['id']=='HASH.mobile-native' and x['status']=='FAIL' for x in r))
 def test_no_runtime_is_incomplete(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'AGENTS.md').write_text('a');(p/'DESIGN.md').write_text('b')
   doc=run(p,{'platform':'web','required_skills':[]},None,p/'out');self.assertEqual(doc['verdict'],'INCOMPLETE');self.assertTrue((p/'out/index.html').is_file())
 def test_browser_detects_overflow(self):
  demo=Path(__file__).resolve().parents[1]/'demo/index.html'
  with tempfile.TemporaryDirectory() as d:
   r=browser(None,{'routes':['/'],'widths':[320,1280]},Path(d),fixture=demo.read_text());self.assertTrue(any(x['id']=='MOB-002' and x['status']=='FAIL' and '320px' in x['scope'] for x in r),r);self.assertTrue(any(x['id']=='MOB-002' and x['status']=='PASS' and '1280px' in x['scope'] for x in r),r);self.assertTrue(any(x['id']=='MOB-001' and x['status']=='REVIEW' for x in r),r)
 def test_empty_coverage_never_passes(self):
  with tempfile.TemporaryDirectory() as d:
   r=browser(None,{'routes':[],'widths':[320]},Path(d),fixture='<html></html>')
   self.assertEqual(r[0]['status'],'NOT TESTED')
 def test_reviewed_skill_installation(self):
  from skills_manager import plan,apply,update
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'project';p.mkdir();s=Path(d)/'source';s.mkdir();f=s/'mobile-native';f.mkdir();(f/'SKILL.md').write_text('reviewed');(f/'reference.md').write_text('notes')
   cfg={'platform':'web','required_skills':['mobile-native']}
   row=plan(p,s,cfg)['skills'][0];self.assertEqual(row['status'],'INSTALL AVAILABLE')
   with self.assertRaises(ValueError):apply(p,s,cfg,{})
   self.assertFalse((p/'.agents').exists())
   self.assertEqual(apply(p,s,cfg,{'mobile-native':row['source_digest']})['skills'][0]['status'],'CURRENT')
   (f/'reference.md').write_text('modified')
   self.assertEqual(plan(p,s,cfg)['skills'][0]['status'],'DIFFERS — REVIEW')
   self.assertEqual((p/'.agents/skills/mobile-native/reference.md').read_text(),'notes')
   changed=plan(p,s,cfg)['skills'][0]
   with self.assertRaises(ValueError):update(p,s,cfg,'mobile-native',{})
   approved={'mobile-native':{'installed':changed['installed_digest'],'replacement':changed['source_digest']}}
   self.assertEqual(update(p,s,cfg,'mobile-native',approved)['skills'][0]['status'],'CURRENT')
   self.assertEqual((p/'.agents/skills/mobile-native/reference.md').read_text(),'modified')
 def test_live_http_report(self):
  from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
  from functools import partial
  from threading import Thread
  from json import loads
  demo=Path(__file__).resolve().parents[1]/'demo'
  srv=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(demo)))
  thread=Thread(target=srv.serve_forever,daemon=True);thread.start()
  try:
   with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'report'
    doc=run(demo,{'platform':'web','required_skills':[],'routes':['/'],'widths':[320,1280]},f'http://127.0.0.1:{srv.server_port}',out)
    self.assertEqual(doc['verdict'],'BLOCK')
    self.assertTrue(any(x['id']=='WEB.HTTP' and x['status']=='PASS' for x in doc['checks']),doc)
    self.assertTrue(any(x['id']=='MOB-002' and x['status']=='FAIL' for x in doc['checks']),doc)
    self.assertTrue((out/'screen-0-320.png').is_file())
    self.assertTrue((out/'elements-0-320.json').is_file())
    from audit_views import lab_view
    run_id = '20261204T000000Z-00000000'
    private_path = Path(d)/'reports/demo'/run_id
    private_path.parent.mkdir(parents=True)
    out.rename(private_path)
    rendered = lab_view(Path(d), [('demo',run_id,doc)], {'element':['0']})
    self.assertIn('Selected element styles', rendered)
    self.assertIn('capture-outline', rendered)
    self.assertIn('name="capture"', rendered)
    out = private_path
    self.assertEqual(loads((out/'report.json').read_text())['verdict'],'BLOCK')
  finally:srv.shutdown();srv.server_close();thread.join()
 def test_design_contract_and_accessibility(self):
  with tempfile.TemporaryDirectory() as d:
   fixture='<html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><button class="primary" style="font-size:12px"></button><img src="bad"></body></html>'
   cfg={'routes':['/'],'widths':[390],'design_checks':[{'id':'DSG-FONT','selector':'.primary','property':'font-size','expected':'16px'},{'id':'DSG-ABSENT','selector':'.not-here','property':'color','expected':'rgb(0, 0, 0)'}]}
   r=browser(None,cfg,Path(d),fixture=fixture)
   self.assertTrue(any(x['id']=='DSG-FONT' and x['status']=='FAIL' for x in r),r)
   self.assertTrue(any(x['id']=='DSG-ABSENT' and x['status']=='NOT TESTED' for x in r),r)
   self.assertTrue(any(x['id']=='A11Y.TITLE' and x['status']=='REVIEW' for x in r),r)
   self.assertTrue(any(x['id']=='A11Y.ALT' and x['status']=='REVIEW' for x in r),r)
if __name__=='__main__':unittest.main()
