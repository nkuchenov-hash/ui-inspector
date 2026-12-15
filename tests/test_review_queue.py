import unittest
from review_queue import integrate

class ReviewQueueTests(unittest.TestCase):
    def test_merge_and_idempotence(self):
        report={"commit":"test","checks":[{"id":"WEB.HTTP","status":"PASS","scope":"record","evidence":"screen-0-800.png"}],"design_review":{"improvements":[{"id":"MEASURED","priority":"high"}]}}
        expert={"commit":"test","reviewed":1,"total":1,"cpu_reviewed":0,"sources":[{"skill":"impeccable","status":"LOADED"}],"screens":[{"scope":"record","capture":"screen-0-800.png","status":"REVIEW","checked":["DESIGN.HIERARCHY"],"findings":[{"criterion":"DESIGN.HIERARCHY","location":"toolbar","before":"Three equal primary buttons","after":"Give recording the dominant action style","why":"Competing action priority","severity":"medium"}]}]}
        integrate(report,expert)
        self.assertEqual(len(report["design_review"]["improvements"]),2)
        item=report["design_review"]["improvements"][1]
        self.assertEqual(item["status"],"AWAITING VALIDATION")
        self.assertEqual(item["action"],"Give recording the dominant action style")
        self.assertTrue(item["source_loaded"])
        integrate(report,expert)
        self.assertEqual(len(report["design_review"]["improvements"]),2)
        self.assertEqual(report["design_review"]["design_verdict"],"REVIEW REQUIRED")
    def test_wrong_capture_is_rejected(self):
        report={"commit":"test","checks":[],"design_review":{"improvements":[]}}
        with self.assertRaises(ValueError):
            integrate(report,{"commit":"test","screens":[{"scope":"record","capture":"wrong.png"}]})

    def test_import_only_matching_capture(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from review_queue import import_agent_review
        with TemporaryDirectory() as tmp:
            directory=Path(tmp)
            picture=directory/"screen-0-800.png"
            picture.write_bytes(b"actual fixture")
            report={"commit":"test","expert_review":{"screens":[{"scope":"record","capture":picture.name,"status":"NOT TESTED","checked":[],"findings":[]}]}}
            review={"commit":"test","reviewer":"test visual reviewer","screens":[{"scope":"record","capture":picture.name,"sha256":hashlib.sha256(picture.read_bytes()).hexdigest(),"checked":["DESIGN.HIERARCHY"],"findings":[]}]}
            import_agent_review(report,review,directory)
            self.assertEqual(report["expert_review"]["reviewed"],1)
            picture.write_bytes(b"changed")
            with self.assertRaises(ValueError):import_agent_review(report,review,directory)

    def test_retest_does_not_close_visual_findings(self):
        from review_queue import attach_retest
        before={"commit":"test","design_review":{"improvements":[{"id":"RULE","findings":[{"scope":"a"},{"scope":"b"}]},{"id":"VISUAL","origin":"visual-review","status":"AWAITING VALIDATION"}]}}
        compare={"before":"test","items":[{"id":"RULE","scope":"a","state":"RESOLVED"},{"id":"RULE","scope":"b","state":"COVERAGE CHANGED"}]}
        attach_retest(before,compare)
        self.assertEqual(before["design_review"]["improvements"][0]["status"],"RETESTED — REVIEW REQUIRED")
        self.assertEqual(before["design_review"]["improvements"][1]["status"],"AWAITING VALIDATION")
