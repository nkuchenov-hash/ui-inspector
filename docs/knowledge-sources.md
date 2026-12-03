# Knowledge sources and rule adoption

| Source | Reviewed revision and license | Adopted practice |
|---|---|---|
| [AI for UI](https://aiforui.dev/skills) and [Emil Kowalski Skills](https://github.com/emilkowalski/skills) | Public site catalog and repository `f2a50de0df80919bea4a498af1c7d2b38bce5ebf`, MIT repository license | Mobile runtime checks and explicit device coverage. Record layout shifts. Scope stress fixtures to the affected surfaces. Keep repeated, confirmed taste decisions scoped. |
| [Cue on ВайбКот](https://vibe-cat.ru/materials/cue-design/) | Article retrieved directly over HTTP. It describes a reference and prompt catalog, with limits on prompt copying. Redistribution permission for the catalog was not verified. | Reference suitability is an optional review criterion. Record the approved reference and the screen/task it applies to. Do not copy prompts or images into this registry. |
| [Impeccable](https://github.com/pbakaus/impeccable) | `6b1eed9ab0ee4ae3b7257ed11024c70f91d5c607`, Apache-2.0 | Review cognitive load, status visibility, action hierarchy and redundant decoration using a real screen. |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | `eceaaca451febd5d6928f7edde90809ad20d7831`, MIT at repository root | Use project/route-specific design system constraints before generic platform or styling advice. |
| [Better Design](https://github.com/Moddingflow/better-design) | `c373ad7fa122b8c0d63b1be756443cc93a56e71d`, MIT, including the skill folder | Check browser computed values against explicit design contracts for typography, spacing and controls. Treat missing selector coverage as untested. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) and [axe-core](https://github.com/dequelabs/axe-core) | W3C Recommendation, axe-core 4.10.3/MPL-2.0 | Run applicable A/AA tags and keep engine output. Manual scenarios and assistive-technology coverage stay explicit. |
| [Web Vitals CLS](https://web.dev/articles/cls) | Public metric definition | Measure unexpected shifts in the observed browser interval. Production field data requires separate collection. |
| [Appium](https://appium.io/docs/en/latest/) | Apache-2.0 framework, driver and device coverage to verify independently | Use as the native adapter target. Browser viewport runs provide zero native or physical-device coverage. |

The registry describes the checks in the project's own words. Package import follows
the package's license, including notices. A root license alone does not establish
licensing of unrelated sites, paid content, or separately licensed assets.
