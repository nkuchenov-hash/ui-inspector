"""Opt-in adapters for trusted local Lighthouse, built Storybook and Maestro reports."""
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit,quote
from xml.etree import ElementTree as ET
from audit_results import result

CATEGORIES=("performance","accessibility","best-practices","seo")
def local_url(url):
    u=urlsplit(url)
    return u.scheme in ("http","https") and u.hostname in ("127.0.0.1","::1","localhost") and not u.username and not u.password

def lighthouse_rows(path,scope="Lighthouse lab",thresholds=None):
    thresholds=thresholds or {}
    doc=json.loads(path.read_text(encoding="utf-8"))
    rows=[]
    for category in CATEGORIES:
        rule="LH."+category.upper().replace("-","_")
        score=doc.get("categories",{}).get(category,{}).get("score")
        if doc.get("runtimeError") or type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
            rows.append(result(rule,"NOT TESTED","Lighthouse score unavailable",path.name,scope,"advisory"));continue
        minimum=thresholds.get(category)
        if minimum is not None and (type(minimum) not in (int,float) or not 0<=minimum<=1):
            raise ValueError("Lighthouse threshold must be between zero and one")
        status="REVIEW" if minimum is None else "PASS" if score>=minimum else "FAIL"
        rows.append(result(rule,status,f"Lab score {score*100:.0f}/100"+(f"; configured minimum {minimum*100:.0f}" if minimum is not None else "; no approved threshold"),path.name,scope,"advisory"))
    return rows

def lighthouse(url,out,thresholds=None,executable=None):
    if not local_url(url):raise ValueError("Lighthouse requires an explicitly trusted local fixture URL")
    out.mkdir(parents=True,exist_ok=True)
    file=out/"lighthouse-report.json"
    if file.exists():raise ValueError("Use a fresh Lighthouse evidence directory")
    cli=executable or shutil.which("lighthouse")
    if not cli:return [result("LH.RUN","NOT TESTED","Install pinned Lighthouse CLI",severity="advisory")]
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            chrome=os.getenv("UI_INSPECTOR_CHROMIUM") or shutil.which("google-chrome") or pw.chromium.executable_path
        env={**os.environ,"CHROME_PATH":chrome}
        proc=subprocess.run([cli,url,"--output=json","--output-path="+str(file.resolve()),
            "--only-categories="+",".join(CATEGORIES),"--quiet",
            "--chrome-flags=--headless --disable-dev-shm-usage"],env=env,capture_output=True,timeout=120)
        if proc.returncode or not file.is_file():
            return [result("LH.RUN","NOT TESTED",f"Lighthouse exited with code {proc.returncode}",severity="advisory")]
        return lighthouse_rows(file,thresholds=thresholds)
    except (OSError,ValueError,subprocess.TimeoutExpired,ImportError):
        return [result("LH.RUN","NOT TESTED","Lighthouse execution or report validation failed",severity="advisory")]

def storybook_routes(directory):
    directory=directory.resolve()
    index=directory/"index.json"
    if not index.is_file() or index.is_symlink() or index.stat().st_size>5_000_000:raise ValueError("Built Storybook index missing or too large")
    doc=json.loads(index.read_text(encoding="utf-8"))
    entries=doc.get("entries")
    if doc.get("v") not in (4,5) or not isinstance(entries,dict):raise ValueError("Unsupported Storybook index schema")
    routes=[]
    for key,entry in sorted(entries.items()):
        if not isinstance(entry,dict) or entry.get("type")!="story":continue
        if key!=entry.get("id") or not re.fullmatch(r"[a-zA-Z0-9_-]{1,200}",key):raise ValueError("Invalid story ID")
        routes.append("/iframe.html?id="+quote(key,safe="")+"&viewMode=story")
    if not routes or len(routes)>100:raise ValueError("Select a built Storybook with 1–100 stories")
    if not (directory/"iframe.html").is_file():raise ValueError("Storybook iframe missing")
    return routes

def maestro_rows(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>5_000_000:raise ValueError("Invalid Maestro JUnit report")
    raw=path.read_bytes()
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)",raw,re.I):raise ValueError("Unsafe XML")
    root=ET.fromstring(raw)
    if root.tag not in ("testsuite","testsuites"):raise ValueError("Expected JUnit XML")
    cases=root.findall(".//testcase")
    if not cases:return [result("MAESTRO.FLOW","NOT TESTED","No reported test cases",path.name,severity="advisory")]
    rows=[]
    for case in cases:
        scope=(case.get("classname","")+" / "+case.get("name","unnamed"))[:300]
        status="FAIL" if case.find("failure") is not None or case.find("error") is not None else "NOT TESTED" if case.find("skipped") is not None else "REVIEW"
        rows.append(result("MAESTRO.FLOW",status,"Imported JUnit result; execution and build identity are not independently attested",path.name,scope,"advisory"))
    return rows
