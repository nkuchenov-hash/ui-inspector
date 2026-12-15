"""Merge visual findings into the canonical improvement checklist, preserving provenance.

Structured expert suggestions are advisory until a reviewer confirms them.
Compact-model observations are a separate validation task, not defects.
"""
import hashlib
from collections import Counter

def finding_id(commit,scope,criterion,location):
    return "UX-"+hashlib.sha256("\0".join((commit,scope,criterion,location)).encode()).hexdigest()[:16]

def integrate(report,expert):
    if expert.get("commit") not in (None,report.get("commit")):raise ValueError("Expert review belongs to a different revision")
    d=report["design_review"]
    captures={r["scope"]:r["evidence"] for r in report["checks"] if r["id"]=="WEB.HTTP" and r["status"]=="PASS"}
    sources={x["skill"] for x in expert.get("sources",[]) if x.get("status")=="LOADED"}
    # Rebuild idempotently; keep objective findings untouched.
    improvements=[i for i in d["improvements"] if i.get("origin")!="visual-review"]
    coverage=Counter()
    for screen in expert.get("screens",[]):
        scope=screen["scope"]
        capture=screen["capture"]
        if captures.get(scope)!=capture:raise ValueError("Expert screen not bound to the audit capture")
        checked=screen.get("checked",[]) if screen.get("status")=="REVIEW" else []
        coverage.update(checked)
        for f in screen.get("findings",[]) if checked else []:
            criterion=f["criterion"]
            if criterion not in checked:raise ValueError("Finding without criterion coverage")
            from design_review import CRITERIA
            source,rule=CRITERIA[criterion]
            item_id=finding_id(report["commit"],scope,criterion,f["location"])
            improvements.append({"id":item_id,"origin":"visual-review","criterion_id":criterion,
                                 "source":source,"source_loaded":source in sources,
                                 "action":f["after"],"priority":"review","status":"AWAITING VALIDATION",
                                 "severity":f["severity"],"location":f["location"],"before":f["before"],"why":f["why"],
                                 "reviewer":screen.get("reviewer",screen.get("model","visual provider")),"source_note":f.get("source_note",""),
                                 "findings":[{"scope":scope,"status":"REVIEW","message":f["location"]+": "+f["before"]+" — "+f["why"],"evidence":capture}],
                                 "retest":"Inspect matching screen and component after an approved fix. Require before/after visual evidence and reviewer confirmation."})
        cpu=screen.get("cpu_observation",{})
        if cpu.get("status")=="REVIEW":
            for i,observation in enumerate(cpu.get("checks",[])):
                improvements.append({"id":finding_id(report["commit"],scope,"CPU",str(i)),"origin":"visual-review",
                                     "source":"compact local model","action":"Validate the observation against the screenshot and pinned criteria before proposing a change.",
                                     "priority":"coverage","status":"AWAITING VALIDATION",
                                     "findings":[{"scope":scope,"status":"REVIEW","message":observation["message"],"evidence":capture}],
                                     "retest":"Confirm or reject the observation; do not generate a fix solely from this model output."})
    d["improvements"]=sorted(improvements,key=lambda x:({"high":0,"review":1,"coverage":2}[x["priority"]],x["id"]))
    d["visual_coverage"]={"reviewed":expert.get("reviewed",0),"total":expert.get("total",0),"cpu_reviewed":expert.get("cpu_reviewed",0),"criteria":dict(coverage),"loaded_skills":sorted(sources),"unreviewed":max(0,expert.get("total",0)-expert.get("reviewed",0))}
    d["design_verdict"]="REVIEW REQUIRED"
    return report


def attach_retest(before,comparison):
    if comparison.get("before")!=before.get("commit"):
        raise ValueError("Retest comparison belongs to a different baseline")
    pairs={(r["id"],r["scope"]):r["state"] for r in comparison["items"]}
    for item in before["design_review"]["improvements"]:
        if item.get("origin")=="visual-review":
            continue
        outcomes=Counter()
        for finding in item["findings"]:
            state=pairs.get((item["id"],finding["scope"]),"COVERAGE CHANGED")
            finding["retest_state"]=state
            outcomes[state]+=1
        item["retest_counts"]=dict(outcomes)
        item["status"]="RESOLVED" if outcomes and outcomes["RESOLVED"]==sum(outcomes.values()) else "RETESTED — REVIEW REQUIRED"
    return before

def import_agent_review(report, review, evidence_directory):
    """Import a separately performed visual review only when every capture hash matches."""
    from design_review import CRITERIA
    import re
    if review.get("commit")!=report.get("commit") or review.get("candidate_sha256")!=report.get("candidate_sha256"):
        raise ValueError("Review revision does not match the candidate")
    expert=report["expert_review"]
    by_scope={s["scope"]:s for s in expert["screens"]}
    verified=[]
    seen=set()
    for screen in review["screens"]:
        scope=screen["scope"]
        name=screen["capture"]
        if scope in seen or not re.fullmatch(r"screen-\d+-\d+(?:-[a-z-]+)?\.png",name):raise ValueError("Invalid reviewed capture")
        seen.add(scope)
        if scope not in by_scope or by_scope[scope]["capture"]!=name:raise ValueError("Review scope does not match")
        path=evidence_directory/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=screen.get("sha256"):
            raise ValueError("Review capture hash differs")
        checked=screen["checked"]
        if not checked or any(c not in CRITERIA for c in checked):raise ValueError("Unknown reviewed criterion")
        for finding in screen["findings"]:
            if finding.get("criterion") not in checked or finding.get("severity") not in ("high","medium","low") or any(not isinstance(finding.get(k),str) or not finding[k].strip() for k in ("location","before","after","why")):
                raise ValueError("Incomplete review finding")
        verified.append((scope,screen))
    for scope,screen in verified:
        current=by_scope[scope]
        # Preserve preliminary CPU output and any actual provider evidence.
        prior=current.get("findings",[])
        findings=prior+[x for x in screen["findings"] if x not in prior]
        checked=list(dict.fromkeys(current.get("checked",[])+screen["checked"]))
        current.update(status="REVIEW",reviewer=review["reviewer"],checked=checked,
                       unreviewed=[c for c in CRITERIA if c not in checked],findings=findings,
                       sha256=screen["sha256"])
    expert["reviewed"]=sum(s["status"]=="REVIEW" for s in expert["screens"])
    expert["reviewers"]=list(dict.fromkeys(expert.get("reviewers",[])+[review["reviewer"]]))
    expert["agent_review_method"]=review.get("method","")
    return report

def publish(site,agent_review=None):
    import json
    from golos_review_cycle import restore_evidence
    reports={}
    for name in ("golos-report.json","golos-r1-report.json","golos-r2-report.json"):
        path=site/name
        if not path.is_file():continue
        d=restore_evidence(json.loads(path.read_text(encoding="utf-8")))
        if d.get("expert_review"):
            if name=="golos-r1-report.json" and agent_review is not None:
                try:import_agent_review(d,agent_review,site/"r1-evidence")
                except ValueError as error:
                    d["expert_review"]["import_warning"]=str(error)
                    print("Visual review not reused:",error)
            integrate(d,d["expert_review"])
        reports[name]=d
    comparison=site/"golos-r2-comparison.json"
    if comparison.is_file() and "golos-r1-report.json" in reports:
        attach_retest(reports["golos-r1-report.json"],json.loads(comparison.read_text(encoding="utf-8")))
    for name,d in reports.items():
        (site/name).write_text(json.dumps(d,ensure_ascii=False),encoding="utf-8")
        print(name,"improvement items:",len(d["design_review"]["improvements"]))

if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("site",type=Path);p.add_argument("--agent-review",type=Path);a=p.parse_args()
    import json
    publish(a.site,json.loads(a.agent_review.read_text(encoding="utf-8")) if a.agent_review else None)
