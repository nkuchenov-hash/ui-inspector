"""Run a trusted, explicitly selected Maestro flow and import its real JUnit report."""
import argparse
import subprocess
import shutil
import sys
from pathlib import Path
from toolkit import maestro_rows

def execute(flow,out,executable=None,device=None):
    if not flow.exists() or flow.is_symlink():raise ValueError("Select an existing reviewed local flow or folder")
    out.mkdir(parents=True,exist_ok=True)
    report=out/"maestro-report.xml"
    if report.exists():raise ValueError("Use a fresh output directory")
    cli=executable or shutil.which("maestro")
    if not cli:raise ValueError("Install Maestro CLI first")
    args=[cli]
    if device:args+=["--device",device]
    args+=["test","--format","JUNIT","--output",str(report.resolve()),str(flow.resolve())]
    proc=subprocess.run(args,timeout=600)
    if not report.is_file():raise RuntimeError("Maestro did not produce JUnit evidence")
    rows=maestro_rows(report)
    if not rows or all(r["status"]=="NOT TESTED" for r in rows):raise RuntimeError("No executed flow evidence")
    return proc.returncode,report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path);p.add_argument("flow",type=Path)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--device")
    p.add_argument("--confirm-execution",required=True,action="store_true",help="Only use on reviewed flows and disposable test devices")
    a=p.parse_args()
    code,path=execute(a.flow,a.out/"maestro-execution",device=a.device)
    imported=subprocess.run([sys.executable,str(Path(__file__).with_name("inspector.py")),str(a.project),"--out",str(a.out/"audit"),"--maestro-report",str(path)])
    raise SystemExit(code or imported.returncode)
