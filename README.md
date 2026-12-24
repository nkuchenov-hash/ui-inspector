# UI Inspector

**GitHub-first project quality tooling. No dedicated server is required.**

Repository, component, browser and native quality auditor with a CLI, HTML and JSON evidence, a project registry and an authenticated loopback control panel.

## Start here

- [Run a public project audit](https://github.com/nkuchenov-hash/ui-inspector/actions/workflows/public-project-audit.yml): choose an owned public repository, ref, and a static directory if available. Enable `lighthouse` only for trusted static content; enable `storybook` for prebuilt story previews. The public job returns a privacy-preserving summary.
- For private repositories and live preview URLs, use the pinned reusable workflow inside the target repository. Keep evidence in private caller artifacts. Choose the exact engine SHA; the default is an immutable combined-engine revision. Use the same reviewed revision for both the workflow and engine.
- Run the local authenticated panel using `python app.py` for project history, evidence, and local AI review. Use CLI adapters for trusted native devices and Maestro flows. No dedicated server is required.
- The [public web console](https://nkuchenov-hash.github.io/ui-inspector/) is a published GOLOS example and review viewer, not a generic authenticated remote execution service. The actual engine runs in GitHub Actions or locally.
- Read the technical gate and design review separately. A finding links to measured evidence; subjective aesthetic judgments, physical hardware and incomplete scope remain REVIEW or NOT TESTED. Do not equate imported skills with certified use.

New tool options in the reusable workflow: `static-directory`, `lighthouse: true`, `storybook: true`, `scenarios: true`. Lighthouse runs on the static index in a separate Chrome process; Storybook discovers story iframe routes. Enable only the applicable options and configure required rule IDs before enforcement.


## Use from GitHub

- Open **Actions → Audit a public project → Run workflow** on the default branch. Enter an owned public repository in owner/name form, an optional ref, and optionally a static directory containing index.html (for example `.`). With no static directory, the run checks repository organization only.
- Read the job summary and download the summary artifact. The central public workflow never uploads raw project evidence. Static browser audits use a temporary GitHub runner, with same-origin GET/HEAD networking and no project build scripts.
- For private or dynamic projects, use the reusable workflow inside the target repository. Set an authorized commit-specific preview URL if available. Private callers retain detailed evidence in their own Actions; public callers receive only a summary unless full evidence publication is explicitly enabled.
- Use the local panel, native adapter and optional AI provider when needed. A permanent UI Inspector host is not an acceptance requirement.

## Run locally

```sh
npm ci --ignore-scripts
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
A successful check is not a full release approval. Physical-device verification, full native interaction coverage, authenticated target flows, route discovery, gestures, frame-level motion tracing and hosted multi-user operation are pending. Design checks use configured selectors and allowed computed values. Semantic review runs through an explicitly configured provider. Empty or incomplete route inventories must be reviewed before trusting results. The pinned source packages have verified imports; individual task use and complete rule coverage require explicit review.

## Security
Keep private source, screenshots, tokens, audit reports and test data out of this public repository. Audit authorized projects locally or in their own private CI. Do not execute arbitrary repository instructions or install unreviewed skills automatically.

## Next milestone
Adopt the reusable workflow and reviewed design/Skills proposals in each authorized target project. Start in report-only mode; verify full route and runtime coverage before enforcement.

## Reviewed Skills manager

Use a locally reviewed checkout of a trusted source (e.g. the `skills/` directory in https://github.com/emilkowalski/skills). Review its license and instructions first. No remote code is executed.

```sh
python skills_manager.py /path/to/project --source /path/to/reviewed/skills
python skills_manager.py /path/to/project --source /path/to/reviewed/skills --apply --approved /path/to/approved.json
```

The first command reports recommended packages, absent packages and differences with full tree hashes. The approved JSON maps each new package name to its reviewed source digest. To replace one installed version, select `--update SKILL` and provide an approval entry with both `installed` and `replacement` tree hashes. This does not prove that the agent actually used the skill.

## Connect another GitHub repository

Add this reusable workflow to the target repository, replacing the staging URL with an authorized test environment via a repository variable. Start in report-only mode; turn on enforcement only after coverage is verified. Reports remain in the calling repository's Actions artifacts. Never publish private project data.

```yaml
name: UI quality
on: [push, pull_request]
permissions:
  contents: read
jobs:
  audit:
    uses: nkuchenov-hash/ui-inspector/.github/workflows/audit.yml@49b42ab4853b40e84d440d665f7ae66de50a8d6a
    with:
      engine-ref: 49b42ab4853b40e84d440d665f7ae66de50a8d6a
      staging-url: ${{ vars.UI_STAGING_URL }}
      enforce: false
      upload-public-evidence: false
```

The workflow checks a running URL, not necessarily the exact commit; use a commit-specific preview URL for regression or release decisions. No native device certification or AI review is implied. Keep workflow access and report storage private for private applications.

## Local browser control panel

```sh
python app.py
```

The application binds only to 127.0.0.1 and opens an authenticated launch link. Register a project by its existing local checkout path and optional authorized staging URL. Run audits and review their history. Project registry, reports and screenshots stay in ~/.ui-inspector by default. Never expose the local port via a public proxy. This is a trusted single-user workstation tool, not a hardened public server.

CLI equivalents:

```sh
python projects.py add example /path/to/checkout --url http://localhost:3000
python projects.py audit example
python projects.py dashboard --open
```

The panel can snapshot a GitHub branch. Start the target separately and connect its authorized preview URL. The reusable GitHub workflow provides a CI integration path.

## Visual regression

Review a real HTTP audit's screenshots manually before approving an immutable baseline directory:

```sh
python visual.py /path/to/report /path/to/project/ui-baselines/v1 --approve
```

Set `"visual_baseline": "ui-baselines/v1"` in the target project's configuration. Optional thresholds: `visual_channel_tolerance` (0–255, default 16) and `visual_changed_limit` (0–1, default 0.005). Use stable test data, identical viewport, browser, fonts and environment. Differences are not automatically accepted; choose a new baseline version only after approval. Keep sensitive screenshots out of public repositories.

Reports link to the current screenshot and pixel-difference image. Missing baselines remain NOT TESTED. Pixel comparison is not semantic design review.

## Design contract

Add `design_checks` to the project configuration, e.g.:

```json
{"design_checks":[{"id":"DSG-PRIMARY-FONT","selector":".primary","property":"font-size","expected":"16px"}]}
```

Values are browser computed CSS values; an expected list allows multiple values. A selector with no matching elements is NOT TESTED. axe-core verifies applicable automated rules. Manual WCAG and assistive-technology coverage remains separate.

CI also produces a synthetic UI audit report as an Actions artifact. Its deliberately defective demo is not a real project audit.


## Development branch

See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) for acceptance and gaps,
[DESIGN.md](DESIGN.md) for the panel contract,
[knowledge sources](docs/knowledge-sources.md) for provenance, and
[pilot results](docs/pilot-results.md) for the sampled applications.

Install the accessibility engine before running browser audits:

```sh
npm ci --ignore-scripts
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
python self_audit.py reports/self
python app.py
```

The program prints the authenticated loopback launch link. Choose Projects to
register a GitHub repository and optional branch or local checkout. Private
GitHub checkouts use the operator’s existing Git credential helper.
The CLI alternative is:

```sh
python projects.py connect-github example owner/repo --branch main --url https://staging.example
python projects.py audit example
```

An audit report records source commit, gate blockers and scoped evidence. To require
additional checks, set `"release_gate": {"required_rules": ["VIS-001", "WEB.CLS"]}`.
Absent required results block the gate. Browser audits include pinned axe-core.
Chromium emulation and automated accessibility results have separate manual coverage
entries. The `--same-origin-read-only` CLI option allows same-origin HTTP GET/HEAD and blocks redirects,
web sockets and service workers. Infrastructure-level isolation is required for a hosted worker.

Browse the Skills catalog or import reviewed packages from pinned commits in a local
upstream checkout. The command keeps license and digest metadata with the version:

```sh
python skill_catalog.py --platform web
python skill_catalog.py --fetch-package emil break-ui
python skill_catalog.py --import-package emil break-ui /path/to/emil/skills
```

Run the manual AI review adapter against a successful capture and an
OpenAI-compatible vision inference endpoint:

```sh
python ai_review.py reports/run-001 screen-0-390.png --endpoint http://127.0.0.1:8000/v1 --model vision-model
```

Use `--context` to include a reviewed extract of a project design contract or
source code. Remote providers require explicit `--allow-remote`; set the key via
`UI_INSPECTOR_REVIEW_KEY`. AI observations are advisory and do not change gate decisions.

### Approved design preferences

Record a user-approved global or project-scoped decision outside the target repository:

```sh
python preferences.py decision.json --project example --approve
```

A decision contains an `id`, `description`, `reason`, and optionally a `check` with
a CSS `selector`, `property`, and `expected` value. Applicable stored decisions
appear as advisory computed-style checks on future project audits. A matching
explicit project design contract takes priority. Accessibility runs independently.

Optional `browser_profiles` adds named Chromium emulations to the existing
viewport matrix: `mobile-landscape`, `mobile-dark`, `mobile-reduced-motion`
and `desktop-dark`. These profiles exercise the corresponding browser settings.
Reduced-motion capture does not verify how a particular interaction animates.

### Exploring evidence in the panel

Use Audits or History to open a report by project and source revision. Violations
filters saved check results by status. Releases shows the latest recorded gate
decision per project. Lab lets you select a saved screenshot, inspect visible controls
and computed styles, and view the approved baseline and pixel differences when
configured. All these pages use the same local authenticated session.

## Local interaction scenarios (opt-in)

Use a disposable unauthenticated local test app (not production data). The audit CLI requires `--scenarios`; a repository configuration alone cannot enable execution. Public and remote URLs are rejected for scenarios. During the scenario phase browser requests are blocked and the context is offline. This is not a security sandbox for hostile code.

```json
{"routes":["/"],"widths":[390],"scenarios":[{"id":"long-title","kind":"long-text","route":"/","selector":"#title","text":"An intentionally long title"},{"id":"empty-title","kind":"empty-text","route":"/","selector":"#title"},{"id":"scroll-list","kind":"touch-scroll","route":"/","selector":"#list","axis":"y","minimum_scroll":30}]}
```

```sh
python inspector.py /path/to/project --url http://127.0.0.1:3000 --out reports/scenarios --scenarios
```

Text scenarios require a single visible text-only leaf and measure additional horizontal overflow, not full UX correctness. Swipe checks use Chromium touch emulation and measure scroll delta. Frame callback intervals are advisory lab evidence only; motion remains REVIEW rather than automatic approval. No native device certification or arbitrary script execution. Scenarios produce JSON and PNG evidence. The Projects panel also offers Run local scenarios for eligible local targets, and Lab shows screenshots and measurements. Richer loading/error scenarios remain pending.

### Local AI review from the panel

Set `UI_INSPECTOR_REVIEW_ENDPOINT` (an HTTP(S) loopback IP endpoint ending in the API version) and `UI_INSPECTOR_REVIEW_MODEL` before launching app.py. Optional `UI_INSPECTOR_REVIEW_KEY` is read from the environment, never the project configuration. Open Lab, select a successful capture, review it for sensitive information, optionally enter approved design context and choose Run local AI review.

The result is stored separately alongside the selected audit, with source commit and capture SHA-256. It is not a release approval. If the image or commit no longer matches, the result is not shown as valid. The panel only permits a loopback provider; the remote CLI retains its explicit opt-in requirement. A local model or trusted local endpoint must actually be running. Provider contract tests use a fixture, not a real model.

For a trusted single-user Linux host, see [private SSH-tunnel deployment](deployment/README.md). No public deployment or isolated untrusted browser worker is provided.

### Native Appium evidence

Use an already running, authorized Appium test session with the native application open. Set the project profile to native or expo. The adapter sends only GET requests to an explicit loopback IP endpoint. It never creates or deletes a session, taps controls, or changes the application.

```sh
python inspector.py /path/to/project --out reports/native-001 --appium-endpoint http://127.0.0.1:4723 --appium-session EXISTING_SESSION_ID
```

Add `--include-native-hierarchy` only if you explicitly authorize saving the potentially sensitive native XML hierarchy. The report links to PNG and JSON evidence. A native snapshot does not verify physical versus simulated device identity, exact installed build, accessibility or interaction behavior. The full runtime gate remains INCOMPLETE. Supported commands are based on the [Appium WebDriver](https://appium.io/docs/en/latest/reference/api/webdriver/) and [Appium protocol](https://appium.io/docs/en/latest/reference/api/appium/) references; driver support must be verified on actual devices.

## GitHub-first onboarding proposal

Generate a proposed configuration and a pinned reusable workflow from a local target checkout without changing its files:

```sh
python onboard.py /path/to/target --out /path/to/proposal --engine-ref FULL_REVIEWED_UI_INSPECTOR_COMMIT_SHA
```

Review the proposal and merge it with existing files in a target pull request; do not overwrite existing AGENTS.md or DESIGN.md. The initial workflow is report-only. The full catalog is available for import; choose task-relevant packages instead of installing all packages everywhere. `python verify_skill_catalog.py` checks all 23 pinned packages, without executing any of their scripts. The Inspector itself requires its own audit and design-review Skills; presence is not proof of actual application by an agent.

The central public workflow reports aggregate rule results, not raw screenshots or private code. On Home Twin at `c8437515`, the static browser audit returned BLOCK (58 PASS, 7 FAIL, 9 REVIEW, 12 NOT TESTED); the seven failures were missing root documents and default Skills, not a claim that the authenticated application was tested. [CI evidence](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47342937113).

## Static web previews in caller repositories

The reusable workflow supports `static-directory` (for example `.` or `web`) in place of `staging-url`. It serves a bounded copy of the caller checkout on the temporary runner, with no build scripts or persistent hosting. Dotfiles, symlinks and downloadable installers/archives are excluded; download links and native builds are not certified. Use a project config with the actual static routes and widths. Do not supply both a static directory and a staging URL. Pin both the workflow and engine to a reviewed revision that supports the input. Results apply to that checked-out snapshot, not an unrelated live deployment.

## Skill application evidence

A coding agent may record its actual decision and affected files in `ui-inspector.skill-usage.json` (schemaVersion 1, applications array). Each entry contains skill, scope, decision, skill_sha256 (the exact installed SKILL.md), and files (path/sha256 pairs from the checked-out project). Hashes must be SHA-256. The audit verifies the files and hashes, marks matching records REVIEW, stale or invalid records FAIL, and missing records NOT TESTED. A matching declaration does not prove that the agent followed the guidance. Keep sensitive decisions out of public commits. See the [fixture example](examples/skill-usage.example.json).

Local opt-in scenarios additionally support `observe-motion` with a visible selector and duration_ms (200–2000) and `large-list` with an inert text-only first child and count (2–200). Motion samples capture requestAnimationFrame intervals, computed transforms, opacity and geometry; no compositor/physical-device certification is implied. List expansion checks for additional horizontal overflow and restores the fixture. Configured local network scenarios also support loading-state and error-state: specify route, a separate same-origin request_path, a visible-state selector, and optional timeout_ms. A GET is held or mocked with HTTP 503; the expected state is checked before closing the isolated page. This is a controlled fixture check, not a live backend availability test.

Record an actual application (do not invent one):
```sh
python skill_usage.py /path/to/project --skill mobile-native --scope "Mobile menu" --decision "Use the approved responsive layout" --file index.html
```

For static caller workflow scenarios, set `scenarios: true` together with `static-directory` and define the explicit scenarios in project config. The default remains off. Never enable mutation or network-state scenarios against production data.

## AI review without a persistent server

The optional CPU adapter uses the pinned [SmolVLM-500M-Instruct](https://huggingface.co/HuggingFaceTB/SmolVLM-500M-Instruct) weights (Apache-2.0) with remote code disabled. Install the optional CPU PyTorch and Transformers dependencies listed in `.github/workflows/ai-cpu-smoke.yml`. Run:
```sh
python ai_cpu_review.py /path/to/report screen-0-390.png --out review.json
```
Only successful HTTP captures are accepted. The first run downloads model weights; inference runs locally. The compact model produces advisory free-text observations, not expert-grade structured approval. The existing OpenAI-compatible provider adapter remains available for stronger models. [Real CPU model smoke test](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47352678444) completed successfully on the Inspector's synthetic fixture. No target project image was sent to an external API.

## Native runtime smoke test

The manual `Real Android native smoke test` workflow creates a disposable emulator and Appium session against the system Settings app, then checks the adapter's actual PNG and hierarchy capture. This does not certify KADR, IImidge, physical hardware, iOS or Windows. The normal native adapter remains read-only against an explicitly authorized existing session.

## Extended toolkit (explicit opt-in)

Install Lighthouse CLI (tested candidate version 12.6.1) separately: `npm install --global --ignore-scripts lighthouse@12.6.1`. Audit trusted static content with `python ci_static.py PROJECT --site-directory . --out REPORT --lighthouse`. Optional `lighthouse_thresholds` maps category names to approved scores in [0,1]. Without thresholds, scores are REVIEW. Lighthouse runs a separate Chrome process; use a disposable runner and trusted fixtures only, without credentials or sensitive data. It does not inherit Playwright's request interception.

For an already built Storybook v4/v5 index, use `python ci_static.py PROJECT --site-directory storybook-static --out REPORT --storybook`. The Inspector enumerates story IDs (not docs entries) and audits their actual iframe previews using the configured viewport matrix. It does not build arbitrary target code or replace Storybook interaction tests.

Run reviewed Maestro flows against an explicitly authorized test device: `python maestro_run.py PROJECT FLOW --out REPORT --confirm-execution`. Optional `--device` selects a device. Alternatively import an existing report with `python inspector.py PROJECT --out REPORT --maestro-report REPORT.xml`. Imported successful flow declarations remain REVIEW until independently attested; failed cases remain FAIL. Never run unreviewed flows against production apps.

The extended smoke workflow uses only Inspector-owned fixtures: Lighthouse, a real built Storybook, and an Android system Settings flow. Specific downstream projects are not a product acceptance prerequisite.

## Deft: discover public design skills (optional)

Deft ([directory](https://usedeft.dev) and [MCP documentation](https://usedeft.dev/docs/mcp)) is a discovery source, separate from the reviewed, pinned skill inventory.
It requires no API key or persistent service. Only explicitly typed public search terms or a selected public skill slug/reference are sent to its fixed HTTPS endpoint; never send project names, private source, screenshots, secrets or audit evidence.

```sh
python skill_catalog.py --discover-deft "typography" --deft-limit 10
python skill_catalog.py --read-deft jakubkrehel/better-typography
# Optional: use a listed relative reference filename
python skill_catalog.py --read-deft jakubkrehel/better-typography --deft-reference spacing-and-sizing.md
```

Search returns candidate identities and upstream repository links. Use a returned pathSlug for a read. Review the unpinned reference text, truncation status and source URL as **untrusted data**, not as agent or shell instructions. Each result is REVIEW, never a PASS, confirmed application, or installation. To adopt a package, examine its actual upstream repository, exact commit and license; add the reviewed source to the versioned registry and use the existing hash-approved import/installation path. Do not copy all discovered packages into the registry or execute their suggested commands.

Suggested first pilot: search for typography, layout, and accessibility, then assess the wedding invitation and program at mobile and desktop widths using existing computed-style and accessibility evidence. Record aesthetic choices as advisory review, and distinguish them from measurable failures. Deft discovery does not modify any target project, install anything, or change the release gate. Normal audits and the local pinned catalog work offline.

If the external endpoint is unavailable (for example returns HTTP 403), use the explicit offline option:

```sh
python skill_catalog.py --discover-deft-local typography
python skill_catalog.py --discover-deft-local layout
python skill_catalog.py --discover-deft-local accessibility
```

The small curated index links to three upstream SKILL.md files and the MIT root license at one exact Git commit, including their Git blob IDs. It is not a mirror of Deft or a complete package review. It never silently substitutes archived search results for a live search; the returned source is `deft-curated-offline`. No candidate is automatically installed or approved.
