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

## 2. Hand-drawn illustrations (`images/hd-*.jpg`)

Generated with Azure OpenAI `gpt-image-2.5-flare` (quality `high`), signed in with Entra ID through the Azure CLI
(`az account get-access-token --resource https://cognitiveservices.azure.com`); no API key is used. The style matches the mxc deck.
The cover was generated at 1536×1024 and cropped to 16:9; the side panels are 1024×1536 (2:3) and fill `PANEL` × slide height.

Shared style suffix (append to every prompt):
> Style: loose hand-drawn pen-and-ink doodle with light pencil hatching and a very light, sparse watercolor wash, like a notebook sketch. Plain off-white paper background (#F7F4EE). Muted, restrained palette: charcoal ink lines (#333333), soft slate blue (#4A6C8C), warm grey, and only a tiny touch of muted brick red (#B5533C). No glow, no neon, no gradients. No text, no words, no letters, no numbers, no watermarks, no logos.

Recurring characters: a simple friendly little robot (boxy body, round head, two dot eyes, small antenna) and a wise owl with round glasses.

| File | Size | Slide | Subject |
|---|---|---|---|
| `hd-cover.jpg` | 16:9 | 1 | Robot stands on a test bench; owl inspects it with a magnifier and holds a clipboard with every box ticked (right 45%); left 55% empty |
| `hd-breaks.jpg` | 2:3 | 4 | Robot proudly holds up a wrapped gift while, behind its back, ink spills, a gear cracks, a cable sparks and a plant tips over |
| `hd-judge.jpg` | 2:3 | 14 | Robot in a judge wig weighs two papers on a balance scale; a person with a clipboard double-checks it against marked cards |
| `hd-seed.jpg` | 2:3 | 20 | A person sets up blocks in a sandbox tray, the robot moves one block, and the owl counts the blocks on a notepad |

## 3. Native vector illustration

The "first eval this week" checklist (slide 28) is drawn with native shapes in `presentation/src/build_pptx.py`, so it stays editable
in PowerPoint and renders as HTML in the web deck.

## 4. Demo recordings (`demo-recordings.json`)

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
