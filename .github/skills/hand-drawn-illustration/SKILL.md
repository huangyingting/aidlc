---
name: hand-drawn-illustration
description: Generate hand-drawn (手绘风格) illustrations for the AIDLC decks with an Azure OpenAI image deployment such as gpt-image, signed in with Entra ID through the Azure CLI, then place them on slides. Use when a slide needs a cover image or side-panel picture, or when the user asks for 手绘图/插图 in the decks.
---

# Hand-drawn illustrations for the decks

All decks share one sketch style (first used in mxc, then evals), so new pictures must match it. The
generator script adds the style text automatically.

## 1. Sign in (Entra ID, Azure CLI only)

The default `az` profile on this machine may be signed in to Azure China. Use a separate Azure CLI
config folder for the global cloud so that login is never touched:

```bash
export AZURE_CONFIG_DIR=~/.azure-global
az cloud set --name AzureCloud
az login --use-device-code --allow-no-subscriptions     # add --tenant <id> if the account has several
az account get-access-token --resource https://cognitiveservices.azure.com --query expiresOn -o tsv
```

Device-code login needs the user. Start it, show them the code and URL, and wait; do not try other
auth methods. Never use or store an API key. Do not use azd or PowerShell.

The script reads the deployment URL from `IMAGE_ENDPOINT` (or `--endpoint`), for example
`https://<resource>.cognitiveservices.azure.com/openai/deployments/<deployment>/images/generations?api-version=2024-02-01`.
Ask the user for it if it is not set. Do not commit it — the repo is public.

## 2. Decide what to draw

Good candidates: the cover (one per deck) and 2–4 content slides with light text, where a picture helps
the story (problems, metaphors, before/after). Do not put pictures on code-heavy or table-heavy slides.

| shape | size from API | saved as | placement in build_pptx.py |
|---|---|---|---|
| `cover` | 1536×1024 | centre-cropped to 1536×864 (16:9) | `img(s,'hd-cover.jpg',0,0,W,H,alt)`; subject in right 45%, title text in the left 55% |
| `panel` | 1024×1536 | 1024×1536 (2:3) | right: `img(s,f,W-PANEL,0,PANEL,H,alt)`; left: `img(s,f,0,0,PANEL,H,alt)` |
| `square` | 1024×1024 | 1024×1024 | inside a card, `fit='contain'` |

Write subjects as concrete scenes, one clear idea each:
- Use the recurring cast: the friendly robot (write `{robot}` and the script expands it), a wise owl with
  round glasses (inspector/judge), and plain human figures. Keep them gently humorous, never scary.
- Never ask for text, labels, numbers, logos, brand marks or real people.
- For `cover`, describe only what goes in the right part; the script already keeps the left empty.

## 3. Generate

```yaml
# /tmp/images.yaml (keep specs out of the repo; record final prompts in the assets README)
- name: hd-cover
  shape: cover
  subject: "{robot} stands on a test bench while an owl with round glasses inspects it through a magnifying glass, holding a clipboard with every box ticked."
- name: hd-judge
  shape: panel
  subject: "{robot} wearing a tiny judge wig weighs two sheets of paper on a balance scale; a person with a clipboard quietly double-checks it."
```

```bash
python .github/skills/hand-drawn-illustration/scripts/generate.py /tmp/images.yaml --dry-run
python .github/skills/hand-drawn-illustration/scripts/generate.py /tmp/images.yaml --out <deck>/presentation/assets/images
```

Each image takes about a minute; up to four run in parallel. Use `--only hd-judge` to redo one image.
`--quality low` is fine for a quick composition check.

## 4. Review before using

Open every JPEG and check: no letters or fake text anywhere (regenerate if there are), the style matches
existing `hd-*.jpg` images, covers leave the left side empty, nothing important sits at the very edge
(panels are cropped to the slide height). Regenerate rather than accept a weak image.

## 5. Put it on the slide

- Relayout the slide around the image (see the deck-authoring skill: narrower content width, `cx=` on
  `header`/`footer`, title must still fit on one line in both languages). Write a meaningful `alt` text.
- Update speaker notes if they refer to positions ("on the left").
- Rebuild, run tests, and screenshot the slide in English and Chinese.
- Add a row per image to `<deck>/presentation/assets/README.md`: file, size, slide, subject — and keep
  the shared style text there, as mxc and evals do.
