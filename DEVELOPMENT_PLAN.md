# UI Inspector development plan

## Current acceptance policy — 2026-12-15

The deliverable is the standalone GitHub-first toolkit, not onboarding or repairing specific downstream repositories. Dedicated hosting is not required. The former Work and toolkit branches have been reconciled; both sets of checks are present in the integration candidate. The rule registry contains 48 explicit entries, and all 23 pinned skill packages have a related-check/review matrix. Vibe Cat coverage and independent/assisted visual decisions are preserved. The real-tool tests and combined CI are the acceptance evidence; old historical notes below are not current status.

The public Pages console displays an example review, not a universal hosted execution service. Audits run through GitHub Actions or the local engine. The remaining coverage limitations are real physical/native hardware and cross-platform behavior, compositor-level performance, complete accessibility, independently established agent use, and expert visual approval. These must stay explicitly untested or review-required rather than becoming automatic PASS.

Baseline: `main` at `91878366fb3d81f3b92498bc20ace2521e78b301`. No other remote
heads or tags were present at initial audit. CI [47213054588](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47213054588)
passed on this exact revision. Preserve reusable CLI, report paths, and approved baselines.

| Stage | Status | Depends on | Acceptance |
|---|---|---|---|
| 1. Repository audit | Complete | GitHub read access | Inventory refs, review code and CI, reproduce 12 baseline tests |
| 2. Core | Verified in local tests | 1 | Missing evidence and untested required checks block release, existing report consumers work |
| 3. Skills Manager | All 23 pinned package imports verified; hash-approved install/update; hash-bound author receipts implemented; independent usage attestation unavailable | 2 | Pinned, licensed import and reviewed installation/update, inventory collisions, verified usage evidence |
| 4. Knowledge sources | Core references and licenses recorded; review depth varies | 3 | Source versions and licenses are documented, applicable rules run or appear as review criteria |
| 5. Rules | Versioned built-in registry; custom rules use project config | 2, 4 | Versioned metadata and evidence fields, objective rules and scoped preferences, coverage validated |
| 6. Test engine | Chromium, axe, layout shift, baselines, extra profiles; local text/touch and expanded motion/list/loading/error scenarios; verify latest CI | 2, 5 | Playwright and axe, scoped screenshots and baselines, motion and stress scenarios, physical and native passes recorded separately |
| 7. AI reviewer | CLI and local panel verified against HTTP fixture; real compact CPU vision inference passed on synthetic UI; expert quality not established | 4–6 | Real screenshots and selected source material, evidence-linked advice, cloud and local provider validation |
| 8. GitHub | Central manual public source/static audit and reusable workflow verified; onboarding implemented and four public integrations activated; private caller CI blocked | 2, 6 | Public/private branch snapshots; commit-linked preview audits; comment/PR changes require approval; reusable CI |
| 9. UI | All ten local sections, report filters, capture comparison, element inspection and verified local scenario action | 2–8 | Responsive navigation, project status, artifact inspector, issue filtering, interactive comparison and reruns |
| 10. Integration tests | Core unit and browser tests pass in CI; reusable workflow verification added | 2–9 | Tests on valid and defective UI with evidence and gate assertions |
| 11. Self-audit | 30 Chromium captures passed mandatory checks locally | 9, 10 | Audit the running panel separately from fixture tests and record remaining defects or manual checks |
| 12. Real projects | four public caller integrations merged; private runtime, actual apps and LIFE OS pending | 10 | Authorized, read-only runs for LIFE OS, ИИМИДЖ, КАДР, MarketRadar, Home Twin; confirm matching targets and runtime access |
| 13. Distribution | GitHub-first Actions and local optional panel; no dedicated server required | 8–12 | Default-branch manual audit and pinned reusable workflow, privacy-safe summaries and optional private evidence |
| 14. Acceptance | GitHub-first core published; explicit extended coverage limitations remain | 1–13 | Verified default branch, GitHub Actions links, integration docs, explicit remaining coverage and target-specific adoption |

## Baseline findings

The existing implementation is a Python local CLI and loopback-only single-user
panel. It includes local history, Chromium screenshot evidence, CSS assertions,
basic accessibility heuristics, approved pixel baselines and an initial digest-based
skill installer. GitHub CI audits a supplied runtime URL without building the target.
Git checkout SHA identifies source only and does not attest to the runtime revision.
There is no production deployment configured in the baseline.

## Current verification

The suite includes a real Chromium accessibility failure with an axe target,
a fail-closed gate, real HTTP capture, screenshot approval and pixel regression.
The authenticated panel was audited at three viewports across ten routes, including
views populated by an actual preceding self-audit. Mandatory checks passed.
Advisory findings and untested manual coverage remain visible.
See [pilot results](docs/pilot-results.md) for exact coverage and observed issues.

Preferences now record approved global or project-scoped decisions. Explicit local
design contracts override matching preference checks. Publish-ready promotion and native device coverage remain acceptance items; permanent hosted deployment is optional.

## Follow-up after 5bf05c7

The existing draft PR is preserved. Opt-in CLI scenarios exercise long/empty leaf text and an emulated touch scroll with JSON/PNG evidence. Frame callback samples remain REVIEW and do not certify animation smoothness. Scenarios are restricted to unauthenticated local environments, with network disabled before executing them. Physical-device testing, loading/error state injection, comparator and gesture expansion, actual model validation and evidence of agent skill use are still pending.

Private single-user launch preparation: [deployment guide](deployment/README.md), systemd user unit and liveness probe. A host and isolated worker have not been provisioned; no public service or live deployment is claimed.

Follow-up verification: [scenario engine CI](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47223780057), [liveness and earlier deployment preparation CI](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47224134955), [scenario panel integration CI](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47224417468). The panel now accepts explicit local-provider AI review requests, preserves the original automatic report, and stores review evidence with a screenshot hash. Real model inference and hosted worker isolation remain open; the review flow passed fixture tests in CI.

AI panel integration verified: [25 tests plus authenticated self-audit and reusable workflow](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47224741728). Native Appium snapshot adapter and integration tests added. Native source and screenshot capture use a pre-existing, explicitly selected loopback session, with raw hierarchy collection opt-in; actual Android/iOS/Windows drivers, devices, app build identity and native gestures remain unverified. Native adapter contract tests passed in CI 47225470366 (27 tests). The release gate does not treat the snapshot as a full runtime audit.


## GitHub-first direction (2026-12-04)

The operator explicitly chose GitHub distribution rather than a dedicated server. The primary product is the repository, reusable workflow, central manual audit and local optional panel. Private or dynamic target applications may supply their own authorized preview environments, but UI Inspector itself needs no server.

- All 20 Emil packages, Impeccable, UI UX Pro Max and Better Design imported from pinned revisions in [CI 47342716223](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47342716223). Imports do not prove an agent has used the skills. Cue remains reference-only.
- Two project-owned Skills are required by the Inspector's own configuration.
- Central public Home Twin static pilot completed in [CI 47342937113](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47342937113); gate BLOCK, 58 PASS, 7 FAIL, 9 REVIEW, 12 NOT TESTED. No target project files were modified.
- Generated onboarding proposals preserve existing target instructions. A target maintainer reviews before adopting. Public summaries omit raw evidence; private caller artifacts retain it.
- Pending extended acceptance: private target pilot, actual model inference, actual native devices, remaining motion and stress scenarios, evidence of agent skill use, and adoption of the workflow in target repositories. LIFE OS is identified as the public Counter repository; source onboarding remains blocked by its independent owner-approval guard. Dedicated hosting is explicitly out of scope.


## Final-coverage follow-up (2026-12-04)

- Default-branch GitHub-first and static caller workflows passed CI [47348346400](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47348346400).
- Report-only onboarding changes (workflow and configuration only) merged into Home Twin, MarketRadar, KADR public, and IImidge public release; their application sources were not edited. Three public static UI pilots ran on their caller checkout; MarketRadar remains repository-only until its own authorized preview is supplied. CI success means the audit ran, not that the app passed its quality gate.
- Private caller workflows failed before usable logs were produced, including a retry. Do not merge those unverified onboarding branches. No private code or evidence was transferred to a public repo.
- Added SHA-256-bound author-declared Skill application receipts. Valid records remain REVIEW; stale/invalid records FAIL; missing records NOT TESTED. Actual agent reasoning cannot be certified from a receipt.
- Expanded opt-in scenarios to sampled motion geometry/styles, large lists, loading indicators and HTTP error states. They use explicit local fixtures and preserve advisory scope. Real compositor performance and physical gestures still need separate testing.
- Actual CPU vision inference [47352678444](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47352678444) returned an advisory review using a pinned compact open-weight model on the synthetic demo. Expert quality and real-project review remain unverified. Optional model and Android-emulator smoke workflows do not require a permanent server.
- Native smoke workflow targets the emulator system Settings app, not any user's application. Physical devices and real KADR/IImidge builds remain external acceptance dependencies. LIFE OS source onboarding is separately tracked.


## Verified GitHub-first release

The extended implementation was merged into main at `6796e5961cc9c7ca033e21005322709384f3d761`. [Main CI](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47354774985) passed; [36 tests and reusable audits](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47354222324), [actual CPU vision](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47354222114) and [actual Android emulator/Appium](https://github.com/nkuchenov-hash/ui-inspector/actions/runs/47354222079) passed before merge. The model's advisory response is not evidence of expert UI quality. The emulator verified window, PNG and hierarchy, not physical hardware or a real target app.

Four public callers are merged. LIFE OS is Counter; its [source onboarding PR](https://github.com/nkuchenov-hash/Counter/pull/572) passed the Inspector audit and its generated structure map was updated from the CI artifact. An existing critical release guard blocks protected content without owner approval. Do not weaken the guard or set its approval digest; leave the onboarding PR unmerged. Private caller CI remains blocked without usable logs. Dedicated hosting is not required. Advanced tools (Lighthouse, Maestro, Storybook), physical-device certification, independent agent-usage proof and expert-grade AI acceptance remain outside verified coverage.


## Toolkit-only acceptance (2026-12-07)

The user clarified that connecting their applications is not the objective. Downstream onboarding, repository-specific failures, and server availability are not acceptance gates for the tool itself. Use owned synthetic and generated fixtures. Preserve native device and agent reasoning limits honestly.

Added optional Lighthouse CLI execution and category scoring; Storybook v4/v5 index discovery and rendered iframe checks; explicit Maestro flow execution and JUnit import. Dedicated smoke jobs invoke the actual tools. The new adapters are pending successful CI; do not mark the entire original specification complete on the basis of adapter creation alone. Remaining gaps include richer design-system source/token extraction, full rule-to-skill mapping, conflict analysis, cross-engine/device coverage, compositor-level motion analysis, and evidence-linked expert AI review quality. See the acceptance matrix below.

| Capability | Acceptance evidence required |
|---|---|
| Skill knowledge | Pinned imports, license, applicability and rule mapping; no inference of use from presence |
| Browser and components | Playwright/axe, Lighthouse, built Storybook previews, baseline and fixture evidence |
| Native | Appium captures and actual Maestro flows; distinguish emulators and devices |
| Motion and stress | Measured scoped interaction, loading/error/list fixtures; distinguish callback and compositor measurements |
| AI reviewer | Real inference with source/skill context, evidence-linked observations, expert evaluation |
| Release gate | Missing mandatory evidence blocks release; advisory opinions remain REVIEW |
| Distribution | GitHub-first workflow and optional local panel; no target repo connection required |
