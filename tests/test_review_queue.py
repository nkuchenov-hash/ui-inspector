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
