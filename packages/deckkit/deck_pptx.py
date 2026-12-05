"""Install the shared PPTX framework into a deck's build_pptx module.

Usage inside decks/<deck>/presentation/src/build_pptx.py::

    from deckkit import deck_pptx as kit
    kit.install(globals(), appear_groups={6: (5, range(2, 32, 5))})
    # ... slide code using tb(), rect(), header(), note() ...
"""
from pathlib import Path

_CORE = Path(__file__).with_name("_pptx_core.py")


def install(namespace, *, appear_groups=None, round_surface_cards=False):
    """Add theme constants, slide helpers, the layout validator and build() to ``namespace``.

    The functions live in the deck module, so they read the deck's own ``slides``,
    ``notes``, ``EN_NOTES`` and ``ZH_TEXT_MAP`` (and tests can patch them there).
    ``appear_groups`` maps a slide index to ``(shapes_per_item, first_shape_indexes)``
    for click-to-appear animations; ``round_surface_cards`` rounds large card rectangles.
    """
    for name in ("EN_NOTES", "ZH_TEXT_MAP"):
        if name not in namespace:
            raise NameError(f"deckkit.deck_pptx.install: define {name} before installing")
    namespace["APPEAR_GROUPS"] = {k: (size, list(starts)) for k, (size, starts) in (appear_groups or {}).items()}
    namespace["ROUND_SURFACE_CARDS"] = round_surface_cards
    exec(compile(_CORE.read_text(encoding="utf-8"), str(_CORE), "exec"), namespace)


def main(build, deck_root, pptx_name):
    """Command line used by ``python -m presentation.src.build_pptx`` in every deck."""
    import argparse
    import os

    here = os.path.join(deck_root, "presentation")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(deck_root, "dist", "pptx", f"{pptx_name}.pptx"))
    ap.add_argument("--images", default=os.path.join(here, "assets", "images"))
    ap.add_argument("--pages-url", default=os.environ.get("PAGES_URL"))
    ap.add_argument("--lang", choices=("en", "zh"), default="en")
    a = ap.parse_args()
    build(a.out, a.images, pages_url=a.pages_url, lang=a.lang)
