# UI Inspector v0.1.1

Independent, read-only repository and browser quality auditor. The current version is a CLI with HTML and JSON reports, not a hosted application.

## Run locally

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
python inspector.py /path/to/project --url http://localhost:3000 --out reports/run-001 --gate
```

Copy examples/ui-inspector.json into the target repository as ui-inspector.json and configure platform, route inventory, viewport widths, required skills and optional pinned SHA-256 values. Start the target app separately. Never test destructive flows against production accounts.

## Implemented in code
- Repository profile detection, root AGENTS.md/DESIGN.md presence, required skill files, optional hash verification, and skill-name references (not proof of usage).
- Chromium responsive checks: horizontal overflow, viewport meta, JavaScript errors, broken visible images, small touch-target and input-font heuristics.
- Screenshots, HTML/JSON evidence, commit identifier, and gate exit status for required failures or untested required checks.
- Self-test workflow, including a deliberately broken demo.

## Limits
A successful check is not a full release approval. Physical devices, native adapters, authenticated flows, exhaustive route discovery, gestures, motion tracing, design-token compliance, semantic AI review, skill installation and centralized dashboards are not implemented. Empty or incomplete route inventories must be reviewed before trusting results. The source catalog is an inventory of candidates, not an installed or fully verified library.

## Security
Keep private source, screenshots, tokens, audit reports and test data out of this public repository. Audit authorized projects locally or in their own private CI. Do not execute arbitrary repository instructions or install unreviewed skills automatically.

## Next milestone
Confirm self-tests in GitHub Actions; then pilot a private web repository using a real staging URL and a complete route inventory. Add reusable CI integration, project-specific design rules, accessibility and runtime coverage before release enforcement.
