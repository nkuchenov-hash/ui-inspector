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
if __name__=='__main__':unittest.main()
