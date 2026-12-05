#!/usr/bin/env python3
"""Build the MXC deck: PPTX, HTML, GitHub Pages copy, demo build and tests."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages"))

from deckkit.cli import Deck, main  # noqa: E402

DECK = Deck(
    root=Path(__file__).resolve().parent,
    slug="mxc",
    pptx_name="Guardrails with Sandboxing - MXC",
    demo_steps=(("install",), ("run", "build")),
)

if __name__ == "__main__":
    main(DECK)
