#!/usr/bin/env python3
"""Build every deck in the AIDLC monorepo, the GitHub Pages landing page, and run all tests.

    python build.py                                  # all decks, all targets
    python build.py --deck evals --target html       # one deck, one target
    python build.py --target test                    # deckkit + every deck's tests

Each deck is built in its own process by <slug>/build.py, so the decks never share
Python module state. Each deck writes its public copy to <slug>/dist/pages/; this script
copies them into dist/site/<slug>/ next to the landing page, ready to deploy.
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "packages"))

from deckkit.cli import site_base_url  # noqa: E402

DECKS = {
    "auto-routing": {
        "en": ("Auto-routing LLMs", "How the right model is picked per task to balance quality, cost and latency, with Microsoft Copilot as the example."),
        "zh": ("大模型自动路由", "如何为每个任务自动选择合适的模型，在质量、成本和延迟之间取得平衡，以 Microsoft Copilot 为例。"),
    },
    "mxc": {
        "en": ("Guardrails with Sandboxing", "Keeping AI agents inside safe boundaries with Microsoft Execution Containers (MXC)."),
        "zh": ("用系统级沙箱隔离 Agent 执行风险", "用 Microsoft Execution Containers (MXC) 把 Agent 的文件、网络和凭证访问控制在安全范围内。"),
    },
    "evals": {
        "en": ("Trust, but verify: evals for Copilot agents", "Repeatable tests for Copilot skills, custom agents and MCP tools with GitHub Copilot Evals and Vally."),
        "zh": ("用评测守住 Copilot Agent 的质量", "用 GitHub Copilot Evals 和 Vally 为 Skill、自定义 Agent 和 MCP 工具编写可重复运行的测试。"),
    },
}


def run(cmd: list[str], cwd: Path) -> None:
    print(f"\n$ {' '.join(cmd)}  (in {cwd.relative_to(ROOT) if cwd != ROOT else '.'})", flush=True)
    subprocess.run(cmd, cwd=str(cwd), check=True)


def landing_page() -> str:
    cards = []
    for slug, meta in DECKS.items():
        en_title, en_desc = meta["en"]
        zh_title, zh_desc = meta["zh"]
        cards.append(
            f'<article class="card"><p class="kicker">{html.escape(slug)}</p>'
            f"<h2>{html.escape(en_title)}</h2><p>{html.escape(en_desc)}</p>"
            f'<p class="zh" lang="zh-CN">{html.escape(zh_title)} · {html.escape(zh_desc)}</p>'
            f'<p class="links"><a href="{slug}/">EN</a><a href="{slug}/zh/" lang="zh-CN">中文</a></p></article>'
        )
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AIDLC learning kits</title>
<style>
:root{{--bg:#F3EEE4;--card:#E9E2D4;--edge:#C9C0AE;--ink:#2B2B2B;--muted:#57534C;--accent:#3F607E}}
*{{box-sizing:border-box;margin:0}}
body{{background:var(--bg);color:var(--ink);font-family:"Inter Tight","Segoe UI Variable Text","PingFang SC","Microsoft YaHei UI",system-ui,sans-serif;padding:56px 24px}}
main{{max-width:1080px;margin:0 auto}}
.bar{{width:56px;height:4px;border-radius:999px;background:var(--accent)}}
.eyebrow{{margin-top:12px;font:700 13px/1 ui-monospace,Consolas,monospace;letter-spacing:.09em;color:var(--accent)}}
h1{{margin:12px 0 8px;font-size:40px;letter-spacing:-.02em}}
.lead{{color:var(--muted);font-size:17px;max-width:720px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;margin-top:36px}}
.card{{background:var(--card);border:1px solid var(--edge);border-radius:14px;padding:22px 24px;box-shadow:0 10px 28px rgba(38,33,26,.055)}}
.kicker{{font:700 12px/1 ui-monospace,Consolas,monospace;letter-spacing:.08em;color:var(--accent);text-transform:uppercase}}
h2{{margin:12px 0 8px;font-size:21px;line-height:1.25}}
.card p{{color:var(--muted);font-size:14.5px;line-height:1.5}}
.card .zh{{margin-top:8px;font-size:13.5px}}
.links{{margin-top:16px;display:flex;gap:8px}}
.links a{{text-decoration:none;font:700 13px/1 ui-monospace,Consolas,monospace;color:#fff;background:var(--accent);border-radius:999px;padding:8px 14px}}
.links a+a{{background:#fff;color:var(--accent);border:1px solid var(--edge)}}
</style></head>
<body><main><div class="bar"></div><p class="eyebrow">AIDLC · LEARNING KITS</p>
<h1>AI agent learning kits</h1>
<p class="lead">Bilingual slide decks with replayable demos. Open a deck, press F for full screen and use the button on the demo slides to replay recorded runs.</p>
<div class="grid">{''.join(cards)}</div></main></body></html>
"""
    return page


def assemble_site() -> None:
    site = ROOT / "dist" / "site"
    if site.exists():
        shutil.rmtree(site)
    site.mkdir(parents=True)
    for slug in DECKS:
        pages = ROOT / slug / "dist" / "pages"
        if pages.is_dir():
            shutil.copytree(pages, site / slug)
    (site / "index.html").write_text(landing_page(), encoding="utf-8", newline="\n")
    (site / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Saved GitHub Pages site {site}/ (landing page + {', '.join(p.name for p in sorted(site.iterdir()) if p.is_dir())})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--deck", action="append", choices=tuple(DECKS), help="deck to build (repeatable, default: all)")
    parser.add_argument("--target", choices=("all", "presentation", "pptx", "html", "demo", "test"), default="all")
    parser.add_argument("--pages-url", default=None, help="Base URL of the GitHub Pages site; each deck is served at <base><deck>/")
    args = parser.parse_args()
    decks = args.deck or list(DECKS)

    if args.target == "test":
        run([sys.executable, "-m", "unittest", "discover", "-s", "packages/deckkit/tests", "-t", "packages"], ROOT)
    base = site_base_url(args.pages_url)
    for slug in decks:
        cmd = [sys.executable, "build.py", "--target", args.target]
        if base and args.target != "test":
            cmd += ["--pages-url", f"{base}{slug}/"]
        run(cmd, ROOT / slug)
    if args.target in ("all", "presentation", "html"):
        assemble_site()


if __name__ == "__main__":
    main()
