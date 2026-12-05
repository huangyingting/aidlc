"""Install the shared single-file HTML renderer into a deck's build_html module.

The deck module defines its Studio (LIVE_DEMO markup, STUDIO_JS) and a few settings,
then calls ``install(globals())``. See _html_core.py for the full list of settings.
"""
import argparse
import os
from pathlib import Path

_CORE = Path(__file__).with_name("_html_core.py")
_REQUIRED = (
    "D", "ZH_TEXT_MAP", "ZH_DEMO_TEXT_MAP", "ZH_DEMO_LAUNCHERS", "REVEAL_ITEMS", "DEMO_LAUNCHERS",
    "LIVE_DEMO", "STUDIO_JS", "DECK_CSS", "DEFAULT_DEMO_JS", "STUDIO_TITLE", "DOC_TITLE",
)


def install(namespace):
    """Add text_html(), slide_html(), CSS, DECK_JS, PUBLIC_JS, JS, build() ... to ``namespace``."""
    missing = [name for name in _REQUIRED if name not in namespace]
    if missing:
        raise NameError(f"deckkit.deck_html.install: define {', '.join(missing)} before installing")
    exec(compile(_CORE.read_text(encoding="utf-8"), str(_CORE), "exec"), namespace)


def main(build, deck_root):
    """Command line used by ``python -m presentation.src.build_html`` in every deck."""
    here = os.path.join(deck_root, "presentation")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(deck_root, "dist", "html", "index.html"))
    ap.add_argument("--images", default=os.path.join(here, "assets", "images"))
    ap.add_argument("--maxw", type=int, default=1600, help="max image edge in px")
    ap.add_argument("--pages-url", default=None, help="GitHub Pages URL for the Slide 1 QR code")
    ap.add_argument("--lang", choices=("en", "zh"), default="en", help="Deck language (en or zh)")
    ap.add_argument("--alt-href", default=None, help="Alternate language deck link")
    ap.add_argument("--public-pages", action="store_true", help="omit Notes, Studio and N/D shortcuts for public GitHub Pages")
    a = ap.parse_args()
    build(a.out, a.images, a.maxw, pages_url=a.pages_url, presenter_tools=not a.public_pages, lang=a.lang, alt_href=a.alt_href)
