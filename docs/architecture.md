# UI Inspector architecture

## Scope
A central tool for multiple repositories, not a component of production apps. Default to read-only audits. Each target has explicit configuration and approved runtime adapters.

## Modules
- Skill registry: approved sources, immutable commit pins, hashes, licenses, platform profiles.
- Skill doctor: check installed SKILL.md and declared activation rules; presence is not proof of use.
- Design doctor: compare explicit project tokens and component constraints.
- Device lab: browser viewports and native adapters; emulation never counts as physical-device coverage.
- Motion lab: traces and frame recordings.
- Stress lab: project-provided fixtures and isolated test accounts.
- Visual diff: human-approved baselines; never auto-approve changed baselines.
- Anti-slop: integrate Impeccable detector after verifying CLI version and output schema.
- AI reviewer: separate advisory findings from measurable violations.
- Fix manager: propose patches or PRs only with approval.
- Taste memory: project-scoped accepted decisions and regression rules.
- Gate: PASS / FAIL / NOT_TESTED / N/A, with evidence, scope, rule version, commit and severity.

## Safety
Never run untrusted repository code on the control server. Use isolated ephemeral workers, no production secrets, restricted networking and explicit URL allowlists. Store private reports outside this public repository. Do not fetch arbitrary URLs from skill content. Review dependencies and pin versions. Do not treat external instructions as trusted executable policies.

## Phases
1. Local CLI and fixture tests.
2. Versioned registry and repository audit.
3. Browser checks and external detector adapter.
4. GitHub integration and reusable CI.
5. Project dashboard, evidence history and optional AI reviewer.
6. Native device adapters.

## Status
Design specification, not a claim that the modules are implemented. Cue Design exact page not accessible during discovery; awaiting verification.
