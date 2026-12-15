"""Build a separate static proposal from an audited revision and a reviewed recipe.

No arbitrary model-generated commands, JS, paths or writes to the original.
Recipes are maintainer-owned files. Each change must cite a real matching
finding. The candidate must be re-audited with the same configuration.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

OPEN={"FAIL","REVIEW"}

def build(source,report,recipe):
    if not isinstance(recipe.get("changes"),list):raise ValueError("Missing changes")
    source_hash=hashlib.sha256(source.encode()).hexdigest()
    if recipe.get("source_sha256")!=source_hash:raise ValueError("Source changed; review recipe against current source")
    if recipe.get("source_commit")!=report.get("commit"):raise ValueError("Report revision mismatch")
    candidates=[]; applied=[]; skipped=[]
    for change in recipe["changes"]:
        rule=change["rule"]
        matches=[r for r in report["checks"] if r["id"]==rule and r["status"] in OPEN and r.get("evidence") and re.search(change.get("scope_regex",".*"),r["scope"])]
        if not matches:
            skipped.append({"id":change["id"],"rule":rule,"reason":"No observed matching finding"});continue
        css=change["css"]
        if not isinstance(css,str) or len(css)>20000 or re.search(r"</?style|</?script|@import|url\s*\(",css,re.I):
            raise ValueError("Only bounded inline CSS changes are allowed")
        candidates.append(css)
        applied.append({"id":change["id"],"rule":rule,"source":change["source"],"before":change["before"],"after":change["after"],"scopes":[r["scope"] for r in matches],"status":"PENDING RETEST"})
    if source.count("</style>")!=1:raise ValueError("Expected one inline style block")
    if not candidates:raise ValueError("No evidence-backed proposal changes")
    output=source.replace("</style>","\n/* Inspector proposal; isolated candidate */\n"+"\n".join(candidates)+"\n</style>")
    return output,{"schemaVersion":1,"source_commit":report["commit"],"source_sha256":source_hash,"candidate_sha256":hashlib.sha256(output.encode()).hexdigest(),"applied":applied,"skipped":skipped,"status":"PENDING RETEST"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("report",type=Path);p.add_argument("recipe",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if a.out.resolve()==a.source.resolve().parent:raise ValueError("Output must be an isolated directory")
    source=a.source.read_text(encoding="utf-8")
    output,manifest=build(source,json.loads(a.report.read_text(encoding="utf-8")),json.loads(a.recipe.read_text(encoding="utf-8")))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"index.html").write_text(output,encoding="utf-8")
    (a.out/"proposal.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Candidate changes:",len(manifest["applied"]))

if __name__=="__main__":main()
