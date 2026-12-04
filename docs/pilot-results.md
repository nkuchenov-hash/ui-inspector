# Read-only pilot results

Public repository checkouts served as static HTTP sites. Chromium ran at 390
and 1280 CSS px with same-origin GET/HEAD networking and service workers disabled.
The runs cover named pages and captured states. No product files were modified.
External resources blocked by the local harness can change the captured appearance.

| Project and revision | Scope | Gate | Observed findings |
|---|---|---|---|
| Home Twin `c8437515` | Public index | BLOCK | Root agent and design documents were absent. The mobile touch-target heuristic needs review. |
| ИИМИДЖ `071b1dda` | Public release preview, index and mobile page | BLOCK | Root design contract was absent. axe requires manual review on the index. |
| КАДР `7050909a` | Public distribution site, home and releases | BLOCK | At 390 px, the home page exceeded the viewport by 18 px. axe reported color contrast on the home page. Root agent and design documents were absent. The Windows application and Android companion were outside this run. |
| MarketRadar `3e2e864a` | Static live preview index | BLOCK | axe reported color contrast. The root design contract was absent. The search backend, marketplace connectivity, and native client were outside this run. |
| LIFE OS | No source checkout or authorized preview identified | NOT TESTED | Coverage awaits the target repository or runtime URL. |

All project reports, including screenshots, remain outside this public repository.
