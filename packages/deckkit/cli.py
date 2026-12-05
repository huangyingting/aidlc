"""Build command shared by every deck's build.py.

Each deck runs ``python build.py --target all|presentation|pptx|html|demo|test`` from its
own folder. Outputs: decks/<slug>/dist/{pptx,html}/ for presenters and docs/<slug>/ at the
repository root for GitHub Pages.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Deck:
    root: Path
    slug: str
    pptx_name: str
    # npm steps for --target demo; ("install",) means "npm ci" when a lockfile exists, else "npm install".
    demo_steps: tuple = field(default_factory=tuple)


def site_base_url(explicit: str | None = None) -> str | None:
    """Base URL of the GitHub Pages site: --pages-url, PAGES_URL, or derived from the git remote."""
    raw = (explicit or os.environ.get("PAGES_URL") or "").strip()
    if not raw:
        try:
            remote = subprocess.check_output(
                ["git", "config", "--get", "remote.origin.url"], cwd=str(REPO_ROOT), text=True, stderr=subprocess.DEVNULL
            ).strip()
        except Exception:
            remote = ""
        match = re.search(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/.]+?)(?:\.git)?$", remote)
        if match:
            owner, repo = match.group("owner"), match.group("repo")
            raw = f"https://{owner}.github.io/" if repo.lower() == f"{owner.lower()}.github.io" else f"https://{owner}.github.io/{repo}/"
    if not raw:
        return None
    return raw if raw.endswith(".html") else raw.rstrip("/") + "/"


def deck_pages_url(deck: Deck, explicit: str | None = None) -> str | None:
    """Pages URL of one deck. An explicit URL is used as is; otherwise <site base>/<slug>/."""
    if explicit:
        explicit = explicit.strip()
        return explicit if explicit.endswith(".html") else explicit.rstrip("/") + "/"
    base = site_base_url()
    return f"{base}{deck.slug}/" if base else None


def _builders():
    from presentation.src import build_html, build_pptx

    return build_pptx, build_html


def build_presentation(deck: Deck, pages_url: str | None) -> None:
    build_pptx, _ = _builders()
    images = str(deck.root / "presentation" / "assets" / "images")
    zh_url = (pages_url.rstrip("/") + "/zh/") if pages_url else None
    build_pptx.build(str(deck.root / "dist" / "pptx" / f"{deck.pptx_name}.pptx"), images, pages_url=pages_url, lang="en")
    build_pptx.build(str(deck.root / "dist" / "pptx" / f"{deck.pptx_name} (zh-CN).pptx"), images, pages_url=zh_url, lang="zh")


def build_site(deck: Deck, pages_url: str | None) -> None:
    _, build_html = _builders()
    images = str(deck.root / "presentation" / "assets" / "images")
    zh_url = (pages_url.rstrip("/") + "/zh/") if pages_url else None
    html_dir = deck.root / "dist" / "html"
    build_html.build(str(html_dir / "index.html"), images, 1600, pages_url=pages_url, presenter_tools=True, lang="en", alt_href="index.zh.html")
    build_html.build(str(html_dir / "index.zh.html"), images, 1600, pages_url=zh_url, presenter_tools=True, lang="zh", alt_href="index.html")
    pages = REPO_ROOT / "docs" / deck.slug
    (pages / "zh").mkdir(parents=True, exist_ok=True)
    build_html.build(str(pages / "index.html"), images, 1600, pages_url=pages_url, presenter_tools=False, lang="en", alt_href="zh/")
    build_html.build(str(pages / "zh" / "index.html"), images, 1600, pages_url=zh_url, presenter_tools=False, lang="zh", alt_href="../")
    print(f"Saved bilingual GitHub Pages copy {pages}/ (no bottom Notes/Studio HUD" + (f", QR -> {pages_url})" if pages_url else ")"))


def build_demo(deck: Deck) -> None:
    if not deck.demo_steps:
        return
    demo_dir = deck.root / "demo"
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise RuntimeError(f"npm is required to check the {deck.slug} demo")
    for step in deck.demo_steps:
        if step == ("install",):
            args = ["ci" if (demo_dir / "package-lock.json").exists() else "install", "--no-audit"]
        else:
            args = list(step)
        subprocess.run([npm, "--prefix", str(demo_dir), *args], check=True)


def run_tests(deck: Deck) -> None:
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "presentation/tests"], cwd=str(deck.root), check=True)


def main(deck: Deck, argv=None) -> None:
    parser = argparse.ArgumentParser(description=f"Build the {deck.slug} deck")
    parser.add_argument("--target", choices=("all", "presentation", "pptx", "html", "demo", "test"), default="all")
    parser.add_argument("--pages-url", default=None, help="Final GitHub Pages URL of this deck (QR code on slide 1)")
    args = parser.parse_args(argv)
    pages_url = deck_pages_url(deck, args.pages_url)
    if args.target in ("all", "presentation", "pptx"):
        build_presentation(deck, pages_url)
    if args.target in ("all", "presentation", "html"):
        build_site(deck, pages_url)
    if args.target in ("all", "demo"):
        build_demo(deck)
    if args.target == "test":
        run_tests(deck)
