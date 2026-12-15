import unittest
from visual_gate import AXES, validate_pair, verdict, validate_assisted

class VisualGateTests(unittest.TestCase):
    def pair(self,state="EQUAL"):
        return {"scope":"record","status":"REVIEWED","axes":{k:{"state":state,"reason":"visible evidence","location":"control"} for k in AXES}}
    def test_passes_cannot_override_visual_regression(self):
        pair=self.pair();pair["axes"]["rhythm"]["state"]="REGRESSED"
        self.assertEqual(verdict([pair],["record"],[],[],[{"status":"REVIEWED"}],{"decision":"ACCEPT"},"PASS")["status"],"REJECTED")
    def test_missing_expert_or_motion_blocks(self):
        self.assertEqual(verdict([],["record"],[],[("unslop","record")],[],None,"PASS")["status"],"BLOCKED")
    def test_owner_rejection_blocks_even_if_all_equal(self):
        self.assertEqual(verdict([self.pair()],["record"],[],[],[{"status":"REVIEWED"}],{"decision":"REJECT"},"PASS")["status"],"REJECTED")
    def test_candidate_order_is_decoded(self):
        response={"axes":{k:{"preference":"A","location":"tile","reason":"clearer"} for k in AXES}}
        self.assertEqual(validate_pair(response,"B")["composition"]["state"],"REGRESSED")
        self.assertEqual(validate_pair(response,"A")["composition"]["state"],"IMPROVED")
        response["axes"].pop("rhythm")
        with self.assertRaises(ValueError):validate_pair(response,"A")
    def test_only_complete_evidence_allows_eligibility(self):
        self.assertEqual(verdict([self.pair()],["record"],[{"skill":"unslop","scope":"record","status":"REVIEWED"}],[("unslop","record")],[{"status":"REVIEWED"}],{"decision":"ACCEPT"},"PASS")["status"],"ELIGIBLE FOR PROMOTION")
    def test_select_clipping(self):
        from playwright.sync_api import sync_playwright
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from design_review import capture_design
        with TemporaryDirectory() as tmp,sync_playwright() as pw:
            b=pw.chromium.launch();p=b.new_page(viewport={"width":800,"height":600})
            p.set_content('<select style="width:60px;font-size:16px"><option>Системная тема</option></select>')
            rows=capture_design(p,"record",Path(tmp),"0-800",False,{})
            self.assertTrue(any(r["id"]=="DESIGN.SELECT.CLIP" and r["status"]=="REVIEW" for r in rows))
            p.locator("select").evaluate("e=>e.style.width='240px'")
            rows=capture_design(p,"record",Path(tmp),"1-800",False,{})
            self.assertTrue(any(r["id"]=="DESIGN.SELECT.CLIP" and r["status"]=="PASS" for r in rows))
            b.close()

    def test_assisted_review_bound_to_exact_capture(self):
        import hashlib
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'screen-0-1280.png').write_bytes(b'capture')
            h=hashlib.sha256(b'capture').hexdigest()
            report={'commit':'a','captures':[{'scope':'record','file':'screen-0-1280.png'}]}
            row={**self.pair(),'before_capture':'screen-0-1280.png','after_capture':'screen-0-1280.png','before_sha256':h,'after_sha256':h,'preserve':'original','alternative':'refine','extra':'inspect'}
            review={'before':'a','after':'a','screens':[row]}
            result=validate_assisted(review,report,report,d,d)
            self.assertEqual(result[0]['review_kind'],'ASSISTED_NOT_BLIND')
            row['after_sha256']='bad'
            self.assertEqual(validate_assisted(review,report,report,d,d)[0]['status'],'STALE')
