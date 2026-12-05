#!/usr/bin/env python3
"""Screenshot slides of a built deck (dist/html) in English and/or Chinese.

    python .github/skills/deck-authoring/scripts/screenshot.py evals --slides 1 4 14 --lang en zh
    python .github/skills/deck-authoring/scripts/screenshot.py evals --all --lang zh --sheet

Slides are 1-based. Build first (python <deck>/build.py --target html). Needs Playwright:
pip install playwright && python -m playwright install chromium.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
FILES = {"en": "index.html", "zh": "index.zh.html"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck")
    ap.add_argument("--slides", nargs="*", type=int, default=[])
    ap.add_argument("--all", action="store_true", help="every slide")
    ap.add_argument("--lang", nargs="+", default=["en", "zh"], choices=list(FILES))
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--out", default=None, help="default /tmp/deck-shots/<deck>")
    ap.add_argument("--sheet", action="store_true", help="also save 2x2 contact sheets (needs Pillow)")
    args = ap.parse_args()

    html_dir = REPO / args.deck / "dist" / "html"
    if not (html_dir / FILES["en"]).exists():
        print(f"{html_dir} not built; run: python {args.deck}/build.py --target html", file=sys.stderr)
        return 1
    total = len(re.findall(r'<section class="slide"', (html_dir / FILES["en"]).read_text(encoding="utf-8")))
    slides = list(range(1, total + 1)) if args.all else args.slides
    if not slides:
        ap.error("give --slides or --all")
    bad = [n for n in slides if not 1 <= n <= total]
    if bad:
        ap.error(f"slides out of range 1..{total}: {bad}")

    from playwright.sync_api import sync_playwright

    out = Path(args.out or f"/tmp/deck-shots/{args.deck}")
    out.mkdir(parents=True, exist_ok=True)
    saved = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": args.width, "height": args.width * 9 // 16})
        for lang in args.lang:
            url = (html_dir / FILES[lang]).as_uri()
            for n in slides:
                page.goto(f"{url}#{n}")
                page.wait_for_timeout(400)
                path = out / f"{lang}-{n:02d}.png"
                page.screenshot(path=str(path))
                saved.append(path)
        browser.close()
    print(f"saved {len(saved)} screenshots to {out}")

    if args.sheet:
        from PIL import Image

        for lang in args.lang:
            shots = [out / f"{lang}-{n:02d}.png" for n in slides]
            for i in range(0, len(shots), 4):
                group = shots[i:i + 4]
                tw, th = 800, 450
                sheet = Image.new("RGB", (tw * 2, th * ((len(group) + 1) // 2)), "white")
                for j, f in enumerate(group):
                    sheet.paste(Image.open(f).resize((tw, th)), ((j % 2) * tw, (j // 2) * th))
                name = out / f"sheet-{lang}-{i // 4 + 1}.jpg"
                sheet.save(name, quality=88)
                print(f"sheet {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
