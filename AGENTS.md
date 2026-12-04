# UI Inspector repository instructions

Read DESIGN.md before changing the interface and DEVELOPMENT_PLAN.md before changing
audit scope. Run npm ci --ignore-scripts and the Python test suite with Playwright.
Keep target repository analysis read-only. Add new checks to the versioned registry,
with actual evidence and explicit status. Keep private project artifacts outside git.

Before changing a check or the release gate, read and apply .agents/skills/ui-inspector-audit/SKILL.md. Before changing the panel, read and apply .agents/skills/ui-inspector-design-review/SKILL.md. Consult the task-specific external source packages through the pinned catalog. Cite actual test runs in the change description; a skill's presence or a claim of usage alone is not proof of application.

GitHub-first: keep automated audits in reusable workflows; keep private reports in their source repository's private Actions artifacts or local storage. Do not make a hosted service a release dependency.
