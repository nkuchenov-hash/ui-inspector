import tempfile,unittest,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from visual import approve,compare,check
class VisualTests(unittest.TestCase):
 def test_pixel_diff_and_explicit_approval(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);r=p/'report';r.mkdir();baseline=p/'baseline';scope='/ @ 390px'
   a=r/'screen-0-390.png';Image.new('RGB',(20,20),'white').save(a)
   doc={'project':'demo','commit':'abc','checks':[{'id':'WEB.HTTP','status':'PASS','scope':scope},{'id':'MOB-002','status':'PASS','scope':scope,'evidence':a.name}]}
   (r/'report.json').write_text(json.dumps(doc))
   approve(r,baseline)
   with self.assertRaises(ValueError):approve(r,baseline)
   out=p/'diff.png'
   self.assertEqual(check(a,baseline,scope,out,'demo')['status'],'PASS')
   self.assertEqual(check(a,baseline,scope,out,'other')['status'],'NOT TESTED')
   self.assertEqual(check(a,baseline,'/other @ 390px',out,'demo')['status'],'NOT TESTED')
   Image.new('RGB',(20,20),'black').save(a)
   result=check(a,baseline,scope,out,'demo');self.assertEqual(result['status'],'FAIL');self.assertEqual(result['ratio'],1)
   self.assertTrue(out.is_file())
 def test_size_mismatch(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);a=p/'a.png';b=p/'b.png'
   Image.new('RGB',(20,20)).save(a);Image.new('RGB',(21,20)).save(b)
   self.assertEqual(compare(a,b,p/'diff.png')['status'],'FAIL')
if __name__=='__main__':unittest.main()
