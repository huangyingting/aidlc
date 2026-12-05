---
name: deck-authoring
description: Create a new bilingual learning kit (deck) or add, edit and relayout slides in an existing one (auto-routing, mxc, evals) in the AIDLC monorepo, including speaker notes, Chinese strings, the Demo Studio and recorded demo replays. Use for any change under <deck>/presentation/ or when adding a new deck folder.
---

# Deck authoring in the AIDLC monorepo

Each top-level folder (`auto-routing/`, `mxc/`, `evals/`) is one learning kit. Its slides are Python code that
builds both the PPTX (python-pptx) and a single-file HTML deck from the same slide operations. The shared
framework is `packages/deckkit/`; never copy its helpers into a deck.

## Layout of a kit

```text
<deck>/
├─ build.py                      # Deck(root, slug, pptx_name, demo_steps) + deckkit.cli.main
├─ presentation/__init__.py      # puts <repo>/packages on sys.path
├─ presentation/src/build_pptx.py  # slides: kit.install(globals(), appear_groups=...) then slide code
├─ presentation/src/build_html.py  # Studio markup/JS + settings, then deck_html.install(globals())
├─ presentation/src/i18n.py      # EN_NOTES, ZH_TEXT_MAP, ZH_DEMO_TEXT_MAP, ZH_DEMO_LAUNCHERS
├─ presentation/assets/images/   # screenshots, hd-*.jpg illustrations
├─ presentation/assets/demo-recordings.json  # recorded demo runs, embedded for offline replay
├─ presentation/tests/           # deck-specific tests only (framework tests live in packages/deckkit/tests)
├─ demo/                         # its own npm project (no npm workspaces: Node versions differ)
├─ labs/                         # optional hands-on labs
└─ dist/                         # build output (pptx/, html/, pages/) — never edit, never commit
```

auto-routing is the exception: its PPTX uses deckkit, but its HTML is still its own `build_html.py`.

## Writing a slide (build_pptx.py)

- Each slide is a block that starts with `s=<0-based index>`. Use the helpers installed by deckkit:
  `tb`, `rect`, `img`, `header`, `footer`, `note`, `card_box`, `banner_box`, `medallion`, `code_panel`,
  `shot`, `chip`, `callout`. Theme constants: `W, H, M, CW, PANEL`, colours `BG CARD CARD2 EDGE INK MUTED
  FOOT CY AMB CODEBG CODE`, fonts `HF BF MF`. Units are EMU.
- `footer(s, '', s+1)` — the number shown is the 1-based slide number.
- Text on the slide is English in code. Every visible English string needs a Chinese entry in `ZH_TEXT_MAP`
  (exact string match, including `\n` and bullet characters). A missing key silently shows English in the
  zh deck.
- Speaker notes: Chinese in `note(s, '...')` in build_pptx.py; English in `EN_NOTES[s]` in i18n.py. Both
  are required; tests compare their counts.
- Side illustration (2:3) on the right: `img(s,'hd-x.jpg',W-PANEL,0,PANEL,H,alt)`, content width
  `cxl=W-PANEL-2*M`, and pass `cx=cxl` to `header(...)` and `footer(...)`. On the left: `img(s,...,0,0,PANEL,H,...)`,
  content starts at `xl=PANEL+M`, width `cxr=W-xl-M`. Full-bleed 16:9 cover: `img(s,...,0,0,W,H,...)` with the
  text block in the left 55%.
- Click-to-appear animations: `appear_groups` in `kit.install(...)` (PPTX) and `REVEAL_ITEMS` in build_html.py
  (HTML) must describe the same slide.

## When you insert, delete or reorder slides

Indexes are hard-coded in several places. Update all of them together:
`note`/`EN_NOTES` keys, `footer` numbers, `appear_groups`, `REVEAL_ITEMS`, `DEMO_LAUNCHERS`,
`ZH_DEMO_LAUNCHERS`, `DEFAULT_DEMO_JS`, any `#<n>` links in the deck README, slide counts in the README and
in `presentation/tests`, and image tables in `presentation/assets/README.md`.

## Layout validation and what it misses

`validate_layout()` runs on every build and fails on: shapes outside the slide, a slide title that wraps to a
second line (shorten the title — do not shrink the font), and overlapping text boxes. It does NOT detect text
that overflows its box vertically or text that is too cramped. Always screenshot changed slides in both
languages (Chinese text is usually shorter per line but wraps differently):

```bash
python .github/skills/deck-authoring/scripts/screenshot.py evals --slides 1 4 14 --lang en zh
# PNGs land in /tmp/deck-shots/<deck>/ ; view them and fix overflow, then rebuild
```

## Build and test

Use a virtualenv with the root `requirements.txt` and activate it (deck tests run with `sys.executable`):

```bash
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python <deck>/build.py --target presentation   # PPTX + HTML + dist/pages (validates layout)
python <deck>/build.py --target test           # deck tests
python build.py --target test                  # deckkit + every deck (run before committing)
python build.py --target html                  # whole Pages site into dist/site/
```

When a deck build changes framework code in `packages/deckkit/`, rebuild every deck and run all tests.

## Demo Studio and recordings

- The Studio replays `presentation/assets/demo-recordings.json` on GitHub Pages; locally, `npm --prefix
  <deck>/demo run demo:web` serves a live bridge that runs the real demo.
- Re-record after changing a demo step: `npm --prefix <deck>/demo run demo:record` (evals accepts one demo:
  `npm --prefix evals/demo run demo:record -- safety`). Recordings come from real runs; the recorder replaces
  local paths and user names with placeholders — check the diff for anything personal before committing.
- Studio labels are translated by string replacement with `ZH_DEMO_TEXT_MAP` (longest keys first). For JS
  strings built by concatenation, map the whole expression (for example
  `"('Run Step '+cur)"`), otherwise Chinese word order breaks ("运行第 1" instead of "运行第 1 步").

## Adding a new kit

1. Copy `evals/` as the template (it uses deckkit for both PPTX and HTML), then remove its slides, demos,
   recordings and images.
2. Set `slug`, `pptx_name` and `demo_steps` in `<deck>/build.py`.
3. Register it in `DECKS` in the root `build.py` (English and Chinese title + one-line description for the
   landing page) and in the table in the root `README.md`.
4. The Pages workflow builds every deck in `DECKS`; the deck is published at `<site>/<slug>/` and `/zh/`.

## Conventions

- Chinese text must read like native writing; use the zh-copy-review skill after changing Chinese strings.
- Illustrations: use the hand-drawn-illustration skill so every deck keeps the same style.
- Commands in slides and docs use bash and the Azure CLI (`az`), not PowerShell or azd, unless the demo itself
  is Windows-only.
