# Presentation assets & demo recordings

## 1. GitHub Copilot Evals product screenshots (`images/evals-canvas-*.png`)

Taken unchanged from the GitHub Copilot Evals documentation website (`github-copilot-evals-website-0.31.2.zip`, attached to the
[`copilot-evals-v0.31.2`](https://github.com/github/evals/releases/tag/copilot-evals-v0.31.2) release; source license: GitHub Limited Use
Source License, internal use). The site's `images/IMAGES.md` notes that these Canvas captures show sample, model-free data, not live model runs;
the slide captions keep that framing.

| File | Original name | What it shows | Slide |
|---|---|---|---|
| `evals-canvas-list.png` | `product-plugin.png` | Evals tab listing evals and suites in the sample `project-maintainer` workspace | 6 |
| `evals-canvas-create.png` | `workbench-create.png` | Create an eval form with the `release-notes` skill selected | 9 |
| `evals-canvas-results.png` | `workbench-results.png` | No-AI release-note check: 1 passed, 1 failed (PM-102 listed) | 13 |
| `evals-canvas-compare.png` | `product-canvas.png` | Saved comparison of original vs revised release-notes skill, with the "does not prove" warnings | 15 |

## 2. Native vector illustrations

The cover scorecard (slide 1) and the "first eval this week" checklist (slide 28) are drawn with native shapes in
`presentation/src/build_pptx.py`, so they stay editable in PowerPoint and render as HTML in the web deck.

## 3. Demo recordings (`demo-recordings.json`)

Produced by `npm --prefix demo run demo:record`, which runs every Studio step for real with `@microsoft/vally-cli` and the GitHub
Copilot CLI, then stores the streamed events per demo and step:

```json
{
  "schemaVersion": 1,
  "runner": "@microsoft/vally-cli@0.22.0",
  "platform": "linux/x64 · node v24…",
  "recordedAt": "…",
  "timings": { "skill": { "1": 7.7 } },
  "steps": { "skill": { "1": [ { "delayMs": 10, "event": { "kind": "step-start", "demo": "skill", "step": 1 } } ] } }
}
```

Event kinds: `step-start`, `output` (terminal text), `score` (checks passed, cases, tokens, judge score; for the compare step also the
baseline/candidate scores, McNemar p-value and judge preferences), `step-done`. Local paths, the user name and temporary trial folders are
replaced with placeholders, and long model waits are shortened for playback.
