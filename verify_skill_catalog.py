"""Verify every installable catalog entry against its pinned upstream revision.

Fetch each source once. No upstream scripts or instructions are executed.
Only manifest metadata is emitted; imported contents remain temporary.
"""
import json
import tempfile
from pathlib import Path
from github_projects import git, repository_name
from rule_registry import sources
from skill_catalog import add_version

def verify_all(library, selected=None):
    results=[]
    for source in sources():
        if not source.get("installable") or (selected and source["id"] not in selected):continue
        names=sorted({n for group in source["profiles"].values() for n in group})
        with tempfile.TemporaryDirectory() as temp:
            try:
                git("-C",temp,"init","--bare")
                git("-C",temp,"fetch","--depth","1","--no-tags","https://github.com/"+repository_name(source["url"])+".git",source["revision"])
            except (ValueError,OSError) as exc:
                results.extend({"source":source["id"],"name":n,"status":"NOT TESTED","reason":type(exc).__name__} for n in names)
                continue
            for n in names:
                try:
                    manifest=add_version(library,source["id"],n,Path(temp))
                    results.append({**manifest,"status":"PASS"})
                except Exception as exc:
                    results.append({"source":source["id"],"name":n,"status":"FAIL","reason":type(exc).__name__})
    return results

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as temp:
        results=verify_all(Path(temp))
    print(json.dumps(results,indent=2))
    raise SystemExit(0 if results and all(r["status"]=="PASS" for r in results) else 1)
