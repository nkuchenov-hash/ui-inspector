import json,sys
from pathlib import Path
from design_gate import evaluate
def main(site):
    a=json.loads((site/"golos-r1-report.json").read_text())
    b=json.loads((site/"golos-r3-report.json").read_text())
    result=evaluate(a,b,site/"r1-evidence",site/"r3-evidence")
    (site/"golos-visual-gate.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print("Independent design gate:",result["verdict"],result["counts"])
if __name__=="__main__":main(Path(sys.argv[1]))
