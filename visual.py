"""Explicit visual baseline approval and image regression evidence."""
import argparse, hashlib, json, shutil
from pathlib import Path
from PIL import Image, ImageChops

def key(scope):
    return hashlib.sha256(scope.encode("utf-8")).hexdigest()

def compare(current,baseline,output,channel_tolerance=16,changed_limit=0.005):
    if not 0<=channel_tolerance<=255 or not 0<=changed_limit<=1:raise ValueError("Invalid visual threshold")
    with Image.open(current) as im: a=im.convert("RGB")
    with Image.open(baseline) as im: b=im.convert("RGB")
    if a.size!=b.size:return {"status":"FAIL","reason":f"Screenshot size changed: {b.size} → {a.size}","ratio":None}
    delta=ImageChops.difference(a,b)
    red,green,blue=delta.split()
    mask=ImageChops.lighter(ImageChops.lighter(red,green),blue).point(lambda v:255 if v>channel_tolerance else 0)
    ratio=mask.histogram()[255]/(a.width*a.height)
    diff=Image.composite(Image.new("RGB",a.size,(255,0,85)),a.convert("L").convert("RGB"),mask)
    diff.save(output)
    return {"status":"FAIL" if ratio>changed_limit else "PASS","reason":f"{ratio:.3%} pixels changed; limit {changed_limit:.3%}; channel tolerance {channel_tolerance}","ratio":ratio}

def approve(report_dir,baseline_dir):
    """Explicit approval only. Creates a new directory; never silently replaces old baseline."""
    report_dir=report_dir.resolve(); baseline_dir=baseline_dir.resolve()
    if baseline_dir.exists():raise ValueError("Baseline directory exists; choose a new version")
    doc=json.loads((report_dir/"report.json").read_text(encoding="utf-8"))
    import re
    scopes={r["scope"] for r in doc["checks"] if r["id"]=="WEB.HTTP" and r["status"]=="PASS"}
    selected={}
    for r in doc["checks"]:
        if r["id"]!="MOB-002" or r["scope"] not in scopes:continue
        pic=r["evidence"]
        if not re.fullmatch(r"screen-\d+-\d+(?:-[a-z-]+)?\.png",pic):raise ValueError("Invalid screenshot reference")
        path=(report_dir/pic).resolve()
        if not path.is_relative_to(report_dir) or not path.is_file():raise ValueError("Missing or external screenshot")
        selected[r["scope"]]=path
    if not selected:raise ValueError("No successfully captured HTTP screens to approve")
    baseline_dir.mkdir(parents=True)
    for scope,path in selected.items():shutil.copyfile(path,baseline_dir/(key(scope)+".png"))
    (baseline_dir/"manifest.json").write_text(json.dumps({"project":doc["project"],"commit":doc["commit"],"scopes":sorted(selected)},ensure_ascii=False,indent=2),encoding="utf-8")

def check(current,directory,scope,output,project,channel_tolerance=16,changed_limit=0.005,evidence_copy=None):
    manifest=directory/"manifest.json"; baseline=directory/(key(scope)+".png")
    if not manifest.is_file():return {"status":"NOT TESTED","reason":"Approved baseline manifest missing","ratio":None}
    doc=json.loads(manifest.read_text(encoding="utf-8"))
    if doc.get("project")!=project or scope not in doc.get("scopes",[]) or not baseline.is_file():return {"status":"NOT TESTED","reason":"No approved baseline for this project and screen","ratio":None}
    if not baseline.resolve().is_relative_to(directory.resolve()):raise ValueError("External baseline file")
    result = compare(current,baseline,output,channel_tolerance,changed_limit)
    if evidence_copy is not None:
        shutil.copyfile(baseline, evidence_copy)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description="Explicitly approve captured screenshots after manual review")
    p.add_argument("report",type=Path);p.add_argument("baseline",type=Path)
    p.add_argument("--approve",action="store_true",required=True)
    a=p.parse_args();approve(a.report,a.baseline)
