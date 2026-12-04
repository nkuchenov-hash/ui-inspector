# UI Inspector design system

UI Inspector is a compact audit console. Lead with the project, audited revision,
release verdict and evidence. Use plain tables for comparable records and short forms
for setup. Put diagnostic detail in a report or expanded disclosure.

## Layout and typography

Use the system UI typeface at 15px with 1.5 line height. Page titles use 28px and
section titles use 19px. Use a single reading column on narrow displays. Wrap URLs
and checks normally. Contain wide tables inside their own scroll region. Use the
spacing scale 4, 8, 12, 16, 24 and 32px.

## Surfaces and components

Use system Canvas and CanvasText with supported light and dark color schemes.
Use a one-pixel divider for separation, with 4px corners on interactive controls.
Keep links underlined and give keyboard focus a visible 2px outline. Text labels
carry status independently of color. Buttons and form controls use a 44px minimum
height. Use no decorative animation or gradients. Include report content in the
accessibility tree, with native controls, headings, and table headers.

## Verification

Run the dashboard in Chromium at 320, 390 and 1280 CSS px and inspect screenshots
and the axe report. An overflow check applies to the page and allows a contained,
keyboard-focusable region for wide tabular data. Check keyboard navigation manually.
