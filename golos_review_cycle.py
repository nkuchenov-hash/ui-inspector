"""GOLOS reference integration for the generic evidence-driven improvement cycle.

The audited input is pinned; the candidate is built into an isolated fixture.
Technical results are paired by rule and screen, not by aggregate score.
"""
import argparse
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path
from ci_static import audit
from proposal_builder import build
from revision_compare import compare

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")

def restore_evidence(doc):
    """Recover exact published finding evidence from the existing checklist."""
    findings={}
    for group in doc.get("design_review",{}).get("improvements",[]):
        for row in group["findings"]:
            findings[(group["id"],row["scope"],row["status"],row["message"])]=row.get("evidence","")
    captures={r["scope"]:r["file"] for r in doc.get("captures",[])}
    for row in doc["checks"]:
        row.setdefault("evidence",findings.get((row["id"],row["scope"],row["status"],row["message"]),captures.get(row["scope"],"")))
    return doc

def fixture(html):
    marker="render();\n</script></html>"
    if html.count(marker)!=1:raise ValueError("Unexpected prototype initialization")
    return html.replace(marker,"""const auditParams=new URLSearchParams(location.search);
skin='studio';mode=auditParams.get('theme')==='light'?'light':'dark';
phone=innerWidth<600;tab=auditParams.get('tab')||'record';
if(tab==='settings')section=auditParams.get('section')||'interface';
render();
</script></html>""")

def config(html):
    routes=['/?tab='+tab+'&theme='+theme for theme in ['light','dark'] for tab in ['record','call','history','models','logs']]
    match=re.search(r'(?:const|let) sections\s*=\s*\{([^}]+)\}',html)
    if not match:raise ValueError("Settings inventory missing")
    keys=re.findall(r'([a-zA-Z_]\w*)\s*:',match.group(1))
    routes+=['/?tab=settings&theme='+theme+'&section='+key for theme in ['light','dark'] for key in keys]
    return {"name":"GOLOS Surface R2","platform":"web","catalog_root_selector":".app","catalog_capabilities":["russian-copy"],"routes":routes,"widths":[360,390,800,960,1280],
            "interaction_selector":".app .main button:not(:disabled), .app .main input[type=checkbox]",
            "motion_evidence":[{"id":"record-tile","routes":[r for r in routes if "tab=record" in r],"widths":[1280,390],"selector":".surfaceKeys>.surfacePrimary"},{"id":"mode","routes":[r for r in routes if "tab=record" in r],"widths":[1280,390],"selector":".surfaceMode button"},{"id":"autopaste","routes":[r for r in routes if "tab=record" in r],"widths":[1280,390],"selector":".surfaceKeys [role=switch]"},{"id":"audio","routes":[r for r in routes if "tab=call" in r],"widths":[1280,390],"selector":".audioRecordKey"},{"id":"settings-toggle","routes":[r for r in routes if "section=app" in r or "section=record" in r],"widths":[1280,390],"selector":".settings input[type=checkbox]"}],
            "geometry_checks":[{"id":"PREF.SURFACE.SQUARE","selector":".surfaceKeys>.surfaceKey","kind":"square","tolerance":2},
              {"id":"PREF.SURFACE.PEERS","selector":".surfaceKeys>.surfaceKey","kind":"equal-size","tolerance":2}],
            "design_checks":[{"id":"PREF.SURFACE.NO-BOUNCE","selector":".surfaceKey","property":"transform","expected":"none"}]}

def run(root,site,recipe_path,out,skills=None,local_cpu=False,full_expert=False):
    source=root/"golos/design/r1/index.html"
    raw=source.read_text(encoding="utf-8")
    before=restore_evidence(load(site/"golos-r1-report.json"))
    recipe=load(recipe_path)
    html,manifest=build(raw,before,recipe)
    candidate=root/"golos-r2-candidate"
    candidate.mkdir(exist_ok=True)
    (candidate/"index.html").write_text(fixture(html),encoding="utf-8")
    save(root/"ui-inspector.json",config(raw))
    out.mkdir(parents=True,exist_ok=True)
    after=audit(root,candidate.name,out,allow_scenarios=True)
    if after["commit"]!=manifest["source_commit"]:raise ValueError("Candidate parent revision mismatch")
    after["candidate_sha256"]=manifest["candidate_sha256"]
    save(out/"report.json",after)
    if skills:
        import os
        from expert_review import batch
        expert=batch(out,skills,out,context=(recipe_path.parent.parent/"web/golos-review-context.md").read_text(encoding="utf-8"),
                     endpoint=os.getenv("UI_INSPECTOR_REVIEW_ENDPOINT","") if full_expert else "",
                     model=os.getenv("UI_INSPECTOR_REVIEW_MODEL","") if full_expert else "",
                     key=os.getenv("UI_INSPECTOR_REVIEW_KEY") if full_expert else None,
                     allow_remote=full_expert,local_cpu=local_cpu and not full_expert,max_captures=110 if full_expert else 6)
    else:
        expert={"status":"REVIEW REQUIRED","reviewed":0,"cpu_reviewed":0,"total":110,"sources":[],"screens":[]}
    delta=compare(before,after)
    delta["after_candidate_sha256"]=manifest["candidate_sha256"]
    by={(r["id"],r["scope"]):r["state"] for r in delta["items"]}
    for change in manifest["applied"]:
        outcomes=Counter(by.get((change["rule"],scope),"COVERAGE CHANGED") for scope in change["scopes"])
        change["retest_counts"]=dict(outcomes)
        change["status"]="RESOLVED" if outcomes and outcomes.get("RESOLVED",0)==sum(outcomes.values()) else "RETESTED — REVIEW REQUIRED"
    manifest["status"]="RETESTED — REVIEW REQUIRED"
    manifest["comparison_counts"]=delta["counts"]
    manifest["expert_reviewed"]=expert["reviewed"]
    manifest["cpu_reviewed"]=expert["cpu_reviewed"]
    captures=[]
    evidence=site/"r2-evidence";evidence.mkdir(exist_ok=True)
    for row in after["checks"]:
        name=row.get("evidence","")
        if row["id"]=="WEB.HTTP" and row["status"]=="PASS" and re.fullmatch(r"screen-\d+-\d+(?:-[a-z-]+)?\.png",name) and (out/name).is_file():
            shutil.copyfile(out/name,evidence/name)
            captures.append({"file":name,"scope":row["scope"]})
    for item in list(out.glob("design-*.json"))+list(out.glob("vibe-*.json")):
        if re.fullmatch(r"(?:design|vibe)-\d+-\d+(?:-[a-z-]+)?\.json",item.name):shutil.copyfile(item,evidence/item.name)
    if len(captures)!=len(before.get("captures",[])):raise ValueError("Candidate capture coverage differs from baseline")
    public={"commit":after["commit"],"candidate_sha256":manifest["candidate_sha256"],"verdict":after["verdict"],
            "counts":dict(Counter(r["status"] for r in after["checks"])),"checks":after["checks"],
            "captures":captures,"design_review":after["design_review"],"expert_review":expert}
    save(site/"golos-r2-report.json",public)
    save(site/"golos-r2-comparison.json",delta)
    save(site/"golos-r2-proposal.json",manifest)
    destination=site/"proposal-r2";destination.mkdir(exist_ok=True)
    # Only a lab display label and back link change in the public wrapper.
    (destination/"index.html").write_text(html,encoding="utf-8")
    save(out/"proposal.json",manifest)
    print("R2 candidate SHA256:",manifest["candidate_sha256"])
    print("R2 applied changes:",len(manifest["applied"]),"captures:",len(captures),"CPU observations:",expert["cpu_reviewed"])
    print("R2 paired outcomes:",json.dumps(delta["counts"]))
    for change in manifest["applied"]: print(change["id"],json.dumps(change["retest_counts"]))
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--site",type=Path,required=True)
    p.add_argument("--recipe",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--skills",type=Path);p.add_argument("--local-cpu",action="store_true");p.add_argument("--full-expert",action="store_true")
    a=p.parse_args()
    run(a.root.resolve(),a.site.resolve(),a.recipe.resolve(),a.out.resolve(),a.skills.resolve() if a.skills else None,a.local_cpu,a.full_expert)
