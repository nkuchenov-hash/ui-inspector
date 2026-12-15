import unittest
from revision_compare import compare

def row(rule,scope,status):
    return {"id":rule,"scope":scope,"status":status,"evidence":"capture.png"}

class RevisionCompareTests(unittest.TestCase):
    def test_scoped_pairing_and_no_false_fixes(self):
        a={"commit":"a","checks":[row("TYPE","record","REVIEW"),row("MOTION","record","FAIL"),row("GEOM","record","PASS"),row("FOCUS","record","FAIL"),row("HIERARCHY","record","NOT TESTED")]}
        b={"commit":"b","checks":[row("TYPE","record","PASS"),row("MOTION","record","NOT TESTED"),row("GEOM","record","FAIL"),row("HIERARCHY","record","REVIEW")]}
        d=compare(a,b);s={r["id"]:r["state"] for r in d["items"]}
        self.assertEqual(s["TYPE"],"RESOLVED")
        self.assertEqual(s["MOTION"],"COVERAGE CHANGED")
        self.assertEqual(s["GEOM"],"REGRESSION")
        self.assertEqual(s["FOCUS"],"COVERAGE CHANGED")
        self.assertEqual(s["HIERARCHY"],"NEW COVERAGE")
        self.assertEqual(d["verdict"],"REVIEW REQUIRED")
    def test_same_id_different_screens(self):
        d=compare({"checks":[row("TYPE","record","FAIL")]},{"checks":[row("TYPE","settings","PASS")]})
        self.assertNotIn("RESOLVED",d["counts"])
