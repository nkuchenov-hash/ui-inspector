"""Generate reviewable GitHub-first onboarding proposals, without editing target repos."""
import argparse
import json
import re
from pathlib import Path
from inspector import detect, DEFAULTS
from rule_registry import sources

def recommend(platform):
    if platform=="web":
        return ["emil-design-eng","mobile-native","break-ui","fix-layout-shift","review-animations","animation-performance"]
    if platform=="expo":
        return ["animate-expo","break-ui"]
    if platform=="native":
        return []
    return []

def package_map(platform):
    entries=[]
    for source in sources():
        if source.get("installable"):
            for name in source.get("profiles",{}).get(platform,[]):
                entries.append({"source":source["id"],"skill":name,"revision":source["revision"],"task_specific":name in source.get("task_specific",[])})
    return entries

def proposal(root,output,engine,platform=None):
    if not re.fullmatch(r"[a-f0-9]{40}",engine):raise ValueError("Use a full immutable engine commit SHA")
    root=root.resolve();output=output.resolve()
    if not root.is_dir():raise ValueError("Target checkout missing")
    if output.is_relative_to(root):raise ValueError("Proposal must be written outside target checkout")
    if output.exists():raise ValueError("Proposal directory already exists")
    profile=platform or detect(root)
    if profile not in DEFAULTS:raise ValueError("Unsupported profile")
    required=recommend(profile)
    cfg={"platform":profile,"required_skills":required,"routes":["/"],"widths":[320,390,1280]}
    workflow="""name: UI Inspector
on:
  workflow_dispatch:
  pull_request:
permissions:
  contents: read
jobs:
  audit:
    uses: nkuchenov-hash/ui-inspector/.github/workflows/audit.yml@ENGINE
    with:
      engine-ref: ENGINE
      staging-url: ${{ vars.UI_STAGING_URL }}
      enforce: false
      upload-public-evidence: false
""".replace("ENGINE",engine)
    notes=["# UI Inspector onboarding proposal","","Review this proposal before merging into the project.","", "## AI agent instructions","Read the project DESIGN.md and the relevant pinned Skills before UI changes.","Apply only relevant Skills; do not infer usage from file presence.", "Include actual CI evidence and record any untested manual coverage.","", "## Required baseline skills"]
    notes.extend("- "+s for s in required)
    if not required:notes.append("- No universal baseline selected; choose platform-specific guidance explicitly.")
    notes+=["","## Adoption","Merge the proposed workflow and config with existing files. Do not overwrite AGENTS.md or the design system.","Set the authorized preview URL through UI_STAGING_URL if appropriate. Leave blank for repository-only checks.","Use the same commit-specific preview for release decisions. Start report-only and enable enforcement after the coverage policy is reviewed.","Private evidence stays in the target private repository. Never publish sensitive screenshots to a public Actions artifact."]
    (output/".github/workflows").mkdir(parents=True)
    (output/".github/workflows/ui-inspector.yml").write_text(workflow,encoding="utf-8")
    (output/"ui-inspector.json").write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8")
    (output/"AGENTS.ui-inspector.md").write_text("\n".join(notes)+"\n",encoding="utf-8")
    (output/"skill-recommendations.json").write_text(json.dumps(package_map(profile),indent=2)+"\n",encoding="utf-8")
    return cfg

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("project",type=Path);p.add_argument("--out",type=Path,required=True);p.add_argument("--engine-ref",required=True);p.add_argument("--platform",choices=tuple(DEFAULTS));a=p.parse_args()
    print(json.dumps(proposal(a.project,a.out,a.engine_ref,a.platform),indent=2))
