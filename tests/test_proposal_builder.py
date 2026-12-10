import hashlib
import unittest
from proposal_builder import build

class ProposalTests(unittest.TestCase):
    def test_isolated_candidate_requires_matching_evidence(self):
        source="<style>button{font-size:10px}</style><button>Start</button>"
        report={"commit":"test","checks":[{"id":"DESIGN.TYPE","scope":"record","status":"REVIEW","evidence":"screen.png"}]}
        recipe={"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"source_commit":"test","changes":[{"id":"font","rule":"DESIGN.TYPE","source":"impeccable","before":"10px","after":"12px","css":"button{font-size:12px}"},{"id":"irrelevant","rule":"DESIGN.CLIP","source":"better-design","before":"clip","after":"wrap","css":"button{overflow:visible}"}]}
        candidate,manifest=build(source,report,recipe)
        self.assertIn("font-size:12px",candidate)
        self.assertNotIn("overflow:visible",candidate)
        self.assertIn("font-size:10px",source)
        self.assertEqual(len(manifest["applied"]),1)
        self.assertEqual(len(manifest["skipped"]),1)
        with self.assertRaises(ValueError):build(source+" ",report,recipe)
        with self.assertRaises(ValueError):build(source,{"commit":"wrong","checks":report["checks"]},recipe)
    def test_reject_script_and_external_css(self):
        source="<style></style>"
        report={"commit":"test","checks":[{"id":"x","scope":"record","status":"FAIL","evidence":"screen.png"}]}
        recipe={"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"source_commit":"test","changes":[{"id":"x","rule":"x","source":"project","before":"x","after":"y","css":"</style><script>alert(1)</script>"}]}
        with self.assertRaises(ValueError):build(source,report,recipe)
