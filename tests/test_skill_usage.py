import json
import tempfile
import unittest
from pathlib import Path
from skill_usage import verify,digest,record,RECEIPT
class SkillUsageTests(unittest.TestCase):
    def test_receipt_is_review_not_pass_and_detects_stale_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);skill=root/".agents/skills/design/SKILL.md"
            skill.parent.mkdir(parents=True);skill.write_text("design guidance")
            file=root/"index.html";file.write_text("first revision")
            self.assertEqual(verify(root,["design"])[0]["status"],"NOT TESTED")
            receipt={"schemaVersion":1,"applications":[{"skill":"design","scope":"Home page","decision":"Use project tokens","skill_sha256":digest(root,".agents/skills/design/SKILL.md"),"files":[{"path":"index.html","sha256":digest(root,"index.html")}]}]}
            (root/RECEIPT).write_text(json.dumps(receipt))
            self.assertEqual(verify(root,["design"])[0]["status"],"REVIEW")
            self.assertEqual(verify(root,["design","motion"])[1]["status"],"NOT TESTED")
            file.write_text("second revision")
            self.assertEqual(verify(root,["design"])[0]["status"],"FAIL")
            receipt["applications"][0]["files"][0]["path"]="../outside"
            (root/RECEIPT).write_text(json.dumps(receipt))
            self.assertEqual(verify(root,["design"])[0]["status"],"FAIL")
    def test_explicit_recording_binds_current_files_and_preserves_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);skill=root/".agents/skills/design/SKILL.md"
            skill.parent.mkdir(parents=True);skill.write_text("design guidance")
            (root/"index.html").write_text("first revision")
            record(root,"design","Home","Use project tokens",["index.html"])
            self.assertEqual(verify(root,["design"])[0]["status"],"REVIEW")
            (root/"index.html").write_text("second revision")
            self.assertEqual(verify(root,["design"])[0]["status"],"FAIL")
            record(root,"design","Home","Update project tokens",["index.html"])
            doc=json.loads((root/RECEIPT).read_text())
            self.assertEqual(len(doc["applications"]),1)
            self.assertEqual(verify(root,["design"])[0]["status"],"REVIEW")
if __name__=="__main__":unittest.main()
