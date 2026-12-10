import unittest,tempfile
from pathlib import Path
from design_gate import evaluate,digest,DIMENSIONS
class GateTests(unittest.TestCase):
    def test_missing_and_regression(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/"a";b=p/"b";a.mkdir();b.mkdir()
            name="screen-0-800.png";(a/name).write_bytes(b"a");(b/name).write_bytes(b"b")
            old={"commit":"old","captures":[{"scope":"record","file":name}]}
            new={"commit":"new","captures":old["captures"]}
            self.assertEqual(evaluate(old,new,a,b)["verdict"],"PENDING")
            r={"scope":"record","before_sha256":digest(a/name),"after_sha256":digest(b/name),"before_commit":"old","after_commit":"new","dimensions":dict.fromkeys(DIMENSIONS,"BETTER"),"reviewer":"test","reason":"test"}
            r["dimensions"]["composition"]="WORSE"
            self.assertEqual(evaluate(old,new,a,b,[r])["verdict"],"REJECTED")
            r["dimensions"]["composition"]="EQUAL"
            self.assertEqual(evaluate(old,new,a,b,[r])["verdict"],"ELIGIBLE FOR OWNER REVIEW")
            (b/name).write_bytes(b"changed")
            self.assertEqual(evaluate(old,new,a,b,[r])["verdict"],"PENDING")
