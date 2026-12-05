#!/usr/bin/env python3
"""Build the evals deck: PPTX, HTML, GitHub Pages copy, demo checks and tests."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages"))

from deckkit.cli import Deck, main  # noqa: E402

DECK = Deck(
    root=Path(__file__).resolve().parent,
    slug="evals",
    pptx_name="Evals for Copilot Agents",
    # Static checks only: install the Vally runner, lint every eval spec, run the demo unit tests. No model calls.
    demo_steps=(("install",), ("run", "lint"), ("test",)),
)

if __name__ == "__main__":
    main(DECK)
