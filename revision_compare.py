"""Revision comparison: pair identical rule + screen scopes, never count missing evidence as improvement."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

KNOWN={"PASS","FAIL","REVIEW","NOT TESTED","N/A"}

def key(row):
    return (row.get("id",""),row.get("scope",""))

def index(doc):
    rows=defaultdict(list)
    for row in doc.get("checks",[]):
        if row.get("status") in KNOWN:rows[key(row)].append(row)
    return rows

def compare(before,after):
    a,b=index(before),index(after)
    items=[]
    for rule,scope in sorted(a.keys()|b.keys()):
        left,right=a.get((rule,scope),[]),b.get((rule,scope),[])
        x=Counter(r["status"] for r in left)
        y=Counter(r["status"] for r in right)
        if not left:state="ADDED"
        elif not right or len(left)!=len(right):state="COVERAGE CHANGED"
        elif x==y:state="UNCHANGED"
        elif y["NOT TESTED"]>x["NOT TESTED"] or y["N/A"]>x["N/A"]:state="COVERAGE CHANGED"
        elif x["PASS"]==len(left) and y["PASS"]<len(right):state="REGRESSION"
        elif y["FAIL"]>x["FAIL"] or y["REVIEW"]>x["REVIEW"] and y["PASS"]<x["PASS"]:state="REGRESSION"
        elif y["PASS"]==len(right) and x["FAIL"]+x["REVIEW"]>0:state="RESOLVED"
        elif y["FAIL"]<x["FAIL"] and y["PASS"]>x["PASS"]:state="IMPROVED"
        elif x["NOT TESTED"]>y["NOT TESTED"]:state="NEW COVERAGE"
        else:state="CHANGED"
        items.append({"id":rule,"scope":scope,"state":state,
                      "before":dict(x),"after":dict(y),
                      "before_evidence":[{"status":r["status"],"message":r.get("message",""),"evidence":r.get("evidence","")} for r in left],
                      "after_evidence":[{"status":r["status"],"message":r.get("message",""),"evidence":r.get("evidence","")} for r in right]})
    counts=Counter(r["state"] for r in items)
    return {"schemaVersion":1,"before":before.get("commit"),"after":after.get("commit"),"counts":dict(counts),
            "verdict":"REVIEW REQUIRED",
            "technical_verdicts":[before.get("verdict"),after.get("verdict")],
            "note":"Paired automated evidence only; visual approval and native runtime are separate.",
            "items":items}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("before",type=Path);p.add_argument("after",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    result=compare(json.loads(a.before.read_text(encoding="utf-8")),json.loads(a.after.read_text(encoding="utf-8")))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Paired comparison:",json.dumps(result["counts"]))
