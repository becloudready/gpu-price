# charts

Draws the daily post images (1080x1350) for `gpuprice.daily_themes`: Chart.js plus the Inter font, screenshotted by
headless Chrome. The Python side writes a spec per slide (`slides_for` in `src/gpuprice/daily_themes.py`) and calls
`node charts/render.mjs <spec.json> <out-dir>`.

```
cd charts && npm ci
PYTHONPATH=src python -m gpuprice.daily_themes --input <daily.json> --out-dir /tmp/out --chip H100 --renderer node
```

- `--renderer auto` (the workflow) uses the matplotlib images when Node, Chrome or the render fails. `--renderer node`
  fails loudly instead.
- Chrome is found as `google-chrome`, `chromium`, or `$CHROME_BIN`.
- To change the look, edit `slide.html`; text and numbers come from Python and are escaped before they reach the page.
