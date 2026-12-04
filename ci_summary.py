"""Privacy-preserving GitHub job summary; never includes source, URLs or evidence text."""
import argparse
import collections
import json
import re
from pathlib import Path

STATUSES=("PASS","FAIL","REVIEW","NOT TESTED","N/A")
VERDICTS={"BLOCK","INCOMPLETE","AUTOMATED CHECKS PASS — review pending"}

def summarize(doc, *, scope="audit"):
    counts=collections.Counter()
    rules=collections.Counter()
    for row in doc.get("checks",[]):
        status=row.get("status")
        if status not in STATUSES:continue
        counts[status]+=1
        if status in ("FAIL","NOT TESTED","REVIEW"):
            # Only known-format rule IDs, never messages, selectors or source paths.
            key=row.get("id","")
            if isinstance(key,str) and re.fullmatch(r"[A-Za-z0-9._*-]{1,80}",key):
                rules[(key,status)]+=1
    verdict=doc.get("verdict")
    if verdict not in VERDICTS:verdict="INCOMPLETE"
    sha=doc.get("commit","")
    commit=sha if isinstance(sha,str) and re.fullmatch(r"[a-f0-9]{40}",sha) else "unknown"
    lines=["# UI Inspector", "", f"**Result:** {verdict}", "",f"Source commit: \`{commit}\`","",
           "| Status | Checks |","|---|---:|"]
    lines += [f"| {s} | {counts[s]} |" for s in STATUSES]
    lines += ["","## Findings by rule","","| Rule | Status | Count |","|---|---|---:|"]
    lines += [f"| \`{id}\` | {status} | {count} |" for (id,status),count in sorted(rules.items())[:100]]
    if not rules:lines += ["| — | — | 0 |"]
    lines += ["","This summary omits source content, URLs, screenshots and evidence text. A source commit is not proof of the running deployment revision. A successful CI job in report-only mode does not imply a passing quality gate."]
    if scope=="repository":
        lines += ["","Repository-only audit; runtime behavior was not tested."]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser();p.add_argument("report",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--scope",choices=("audit","repository"),default="audit");a=p.parse_args()
    if a.report.is_file():
        doc=json.loads(a.report.read_text(encoding="utf-8"))
        body=summarize(doc,scope=a.scope)
    else:body="# UI Inspector\n\nINCOMPLETE — no audit report was produced.\n"
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(body,encoding="utf-8")
    print(body)
if __name__=="__main__":main()
