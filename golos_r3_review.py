"""Re-inspect an independent screen-level proposal against the R1 visual critique."""
import argparse,hashlib,json,re,shutil
from collections import Counter
from pathlib import Path
from ci_static import audit
from golos_review_cycle import config,fixture,load,save,restore_evidence
from revision_compare import compare
from review_queue import finding_id,integrate
from expert_review import batch

def run(root,site,out,skills,review_path,full=False):
    import os
    source=root/"golos/design/r3/index.html"
    raw=source.read_text(encoding="utf-8")
    before=restore_evidence(load(site/"golos-r1-report.json"))
    review=load(review_path)
    assert before["commit"]==review["commit"]
    candidate=root/"golos-r3-fixture"
    candidate.mkdir(exist_ok=True)
    (candidate/"index.html").write_text(fixture(raw),encoding="utf-8")
    save(root/"ui-inspector.json",{**config(raw),"name":"GOLOS Surface R3"})
    out.mkdir(parents=True,exist_ok=True)
    after=audit(root,candidate.name,out,allow_scenarios=True)
    assert after["commit"]=="f88eeab789950d5c7529e428c216f19bf85db3cf"
    expert=batch(out,skills,out,endpoint=os.getenv("UI_INSPECTOR_REVIEW_ENDPOINT","") if full else "",model=os.getenv("UI_INSPECTOR_REVIEW_MODEL","") if full else "",key=os.getenv("UI_INSPECTOR_REVIEW_KEY") if full else None,allow_remote=full,max_captures=110)
    integrate(after,expert)
    delta=compare(before,after)
    captures=[]; evidence=site/"r3-evidence";evidence.mkdir(exist_ok=True)
    for row in after["checks"]:
        name=row.get("evidence","")
        if row["id"]=="WEB.HTTP" and row["status"]=="PASS" and re.fullmatch(r"screen-\d+-\d+(?:-[a-z-]+)?\.png",name) and (out/name).is_file():
            shutil.copyfile(out/name,evidence/name);captures.append({"file":name,"scope":row["scope"]})
    for item in list(out.glob("design-*.json"))+list(out.glob("vibe-*.json")):
        if re.fullmatch(r"(?:design|vibe)-\d+-\d+(?:-[a-z-]+)?\.json",item.name):shutil.copyfile(item,evidence/item.name)
    for item in out.glob("motion-*"):
        if re.fullmatch(r"motion-\d+-\d+(?:-[a-z]+)?-[a-z0-9-]+\.(?:png|json)",item.name):shutil.copyfile(item,evidence/item.name)
    if {r["scope"] for r in captures}!={r["scope"] for r in before["captures"]}:raise ValueError("R3 capture scope mismatch")
    # Keep visual review distinct from automated retests. These are implementation
    # claims awaiting actual independent before/after visual verification.
    revised={
      "record":["Primary recording command made explicit inside the tile; model action and mode choices restyled; editor toolbar aligned."],
      "call":["Duplicate shortcut removed from headline; selected scenario marked with a surface; explicit recording command."],
      "history":["Clear history made secondary; disclosure chevron added."],
      "models":["Active-model summary and rows compacted; desktop metric labels no longer repeated."],
      "logs":["Build information collapsible; log fills the workspace; latest scroll command corrected."],
      "settings":["Settings grouped by task; aligned control column and active navigation background; direct link to audio; optical switch restyled."]
    }
    changes=[]
    for screen in review["screens"]:
        scope=screen["scope"]
        old_picture=site/"r1-evidence"/screen["capture"]
        if hashlib.sha256(old_picture.read_bytes()).hexdigest()!=screen["sha256"]:raise ValueError("Visual baseline hash mismatch")
        new=next(r for r in captures if r["scope"]==scope)
        tab=re.search(r"tab=([a-z]+)",scope).group(1)
        for f in screen["findings"]:
            changes.append({"id":finding_id(before["commit"],scope,f["criterion"],f["location"]),"scope":scope,
              "criterion":f["criterion"],"location":f["location"],"before":f["before"],"recommendation":f["after"],
              "source":f.get("source_note",""),"implementation":revised.get(tab,[]),
              "before_capture":screen["capture"],"after_capture":new["file"],"status":"VISUAL RETEST REQUIRED"})
    public={"commit":after["commit"],"verdict":after["verdict"],"counts":dict(Counter(r["status"] for r in after["checks"])),
            "checks":after["checks"],"captures":captures,"design_review":after["design_review"],"expert_review":expert}
    save(site/"golos-r3-report.json",public)
    save(site/"golos-r3-comparison.json",delta)
    save(site/"golos-r3-review.json",{"before":before["commit"],"after":after["commit"],"changes":changes,"status":"VISUAL RETEST REQUIRED"})
    destination=site/"proposal-r3";destination.mkdir(exist_ok=True)
    (destination/"index.html").write_text(raw.replace('href="../r1/"','href="../proposal/"'),encoding="utf-8")
    print("R3 captures:",len(captures))
    print("R3 paired outcomes:",json.dumps(delta["counts"]))
    print("R3 visual findings paired:",len(changes))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","site","out","skills","review"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--full-expert",action="store_true")
    a=p.parse_args()
    run(a.root.resolve(),a.site.resolve(),a.out.resolve(),a.skills.resolve(),a.review.resolve(),a.full_expert)
