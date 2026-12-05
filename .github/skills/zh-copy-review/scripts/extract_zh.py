#!/usr/bin/env python3
"""Extract every Chinese string of a deck for review, and flag likely problems.

    python .github/skills/zh-copy-review/scripts/extract_zh.py evals            # writes /tmp/zh-review/evals.md
    python .github/skills/zh-copy-review/scripts/extract_zh.py evals --flags-only

Covers slide text (ZH_TEXT_MAP), Studio/demo strings (ZH_DEMO_TEXT_MAP, ZH_DEMO_LAUNCHERS) in
presentation/src/i18n.py, and Chinese speaker notes (note(s, '...') in build_pptx.py). Each entry has
file:line so it can be edited directly. Flags are hints for a human-style read, not rules.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
MAPS = ("ZH_TEXT_MAP", "ZH_DEMO_TEXT_MAP", "ZH_DEMO_LAUNCHERS")
CJK = r"[\u3400-\u9fff]"

# Words that often signal translationese or buzzwords in these decks. Review each hit in context.
WATCHLIST = {
    "落地": "接下来怎么做 / 实际使用 / 上线",
    "赋能": "帮助 / 支持",
    "抓手": "办法 / 切入点",
    "闭环": "完整流程 / 循环",
    "打通": "连接 / 接入",
    "锚定": "准确匹配 / 对准",
    "宿主": "指“在哪里使用”时改成 使用入口；沙箱语境用 宿主程序/宿主机",
    "护栏": "限制 / 约束",
    "驻留": "存放在 / 留在",
    "硬过滤": "直接排除",
    "翻转": "变化 / 从失败变成通过",
    "颗粒度": "粒度 / 细到什么程度",
    "心智": "习惯 / 理解",
    "范式": "方式 / 做法",
    "底座": "基础 / 底层",
    "链路": "流程 / 调用过程",
    "沉淀": "积累 / 保存",
    "诚实地": "客观地",
    "替代指标": "表面检查",
    "运行时": "运行环境（指 Copilot 等软件的版本时；编程语言的 runtime 可保留）",
    "进行": "（多半可删）",
    "通过……的方式": "（直接用动词）",
}
# Correct technical terms that contain a watchlist word.
ALLOWED = ("宿主机", "宿主程序", "宿主应用", "宿主目录")  # normal in sandbox/VM context


def lit(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def collect_maps(path: Path) -> list[tuple[str, int, object, object]]:
    """(map name, line, key, value) from `X = {...}` and `X.update({...})` in i18n.py."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []

    def take(name: str, d: ast.Dict):
        for k, v in zip(d.keys, d.values):
            key, val = lit(k), lit(v)
            if val is not None:
                out.append((name, v.lineno, key, val))

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in MAPS:
                    take(t.id, node.value)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "update"
              and isinstance(node.func.value, ast.Name) and node.func.value.id in MAPS and node.args
              and isinstance(node.args[0], ast.Dict)):
            take(node.func.value.id, node.args[0])
    return sorted(out, key=lambda r: r[1])


def collect_notes(path: Path) -> list[tuple[int, int, str]]:
    """(slide index, line, text) for every note(s, '...') call; s is read from the latest `s=<n>`."""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    slide_at = {}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "s" and isinstance(node.value, ast.Constant) and isinstance(node.value.value, int)):
            slide_at[node.lineno] = node.value.value
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "note" and len(node.args) >= 2:
            text = lit(node.args[1])
            if isinstance(text, str):
                prior = [ln for ln in slide_at if ln <= node.lineno]
                out.append((slide_at[max(prior)] if prior else -1, node.lineno, text))
    return sorted(out, key=lambda r: r[1])


def flags_for(text: str, key=None) -> list[str]:
    found = []
    cleaned = text
    for term in ALLOWED:
        cleaned = cleaned.replace(term, "")
    for word, hint in WATCHLIST.items():
        if word in cleaned:
            found.append(f"「{word}」→ {hint}")
    if re.search(rf"{CJK}[,;:?!]|[,;:?!]{CJK}", text):
        found.append("中文句子里用了半角标点")
    if re.search(rf"{CJK}\s*\(|\)\s*{CJK}", text) and not re.search(r"\([\w./:+-]*\)", text):
        found.append("中文里用了半角括号")
    if re.search(r"(的的|了了|是是|在在)", text):
        found.append("重复字")
    if isinstance(key, str) and key == text and re.search(r"[A-Za-z]{4,}\s+[A-Za-z]{4,}", key):
        found.append("可能没有翻译（与英文原文相同）")
    if not isinstance(key, tuple) and len(text) > 90 and text.count("，") >= 6 and "。" not in text:
        found.append("长句，逗号过多，考虑拆句")
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck")
    ap.add_argument("--out", default=None, help="default /tmp/zh-review/<deck>.md")
    ap.add_argument("--flags-only", action="store_true", help="print flagged entries only, to stdout")
    args = ap.parse_args()

    src = REPO / args.deck / "presentation" / "src"
    i18n, pptx = src / "i18n.py", src / "build_pptx.py"
    if not i18n.exists():
        print(f"no {i18n}", file=sys.stderr)
        return 1
    rel = lambda p: p.relative_to(REPO).as_posix()  # noqa: E731

    sections: dict[str, list[str]] = {name: [] for name in (*MAPS, "notes")}
    flagged: list[str] = []
    for name, line, key, val in collect_maps(i18n):
        zh = val[2] if name == "ZH_DEMO_LAUNCHERS" and isinstance(val, tuple) else val
        if not isinstance(zh, str) or not re.search(CJK, zh):
            continue
        en = key if isinstance(key, str) else f"slide {key + 1}" if isinstance(key, int) else key
        entry = f"- `{rel(i18n)}:{line}` — EN: {en!s}\n  - 中文：{zh}"
        sections[name].append(entry)
        f = flags_for(zh, key)
        if f:
            flagged.append(f"- `{rel(i18n)}:{line}` {zh[:60]}{'…' if len(zh) > 60 else ''}\n  - " + "；".join(f))
    if pptx.exists():
        for slide, line, text in collect_notes(pptx):
            sections["notes"].append(f"### 第 {slide + 1} 页 · `{rel(pptx)}:{line}`\n\n{text}\n")
            f = flags_for(text)
            if f:
                flagged.append(f"- 备注 第 {slide + 1} 页 `{rel(pptx)}:{line}`\n  - " + "；".join(f))

    report = [f"# {args.deck} 中文文案审校清单\n", f"## 可能有问题的地方（{len(flagged)}）\n", *flagged, ""]
    if args.flags_only:
        print("\n".join(report))
        return 0
    titles = {"ZH_TEXT_MAP": "幻灯片文字", "ZH_DEMO_TEXT_MAP": "演示工作台文字", "ZH_DEMO_LAUNCHERS": "演示启动按钮",
              "notes": "讲者备注"}
    for name, entries in sections.items():
        if entries:
            report += [f"## {titles[name]}（{len(entries)}）\n", *entries, ""]
    out = Path(args.out or f"/tmp/zh-review/{args.deck}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(report), encoding="utf-8")
    counts = ", ".join(f"{titles[k]} {len(v)}" for k, v in sections.items() if v)
    print(f"{counts}; flagged {len(flagged)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
