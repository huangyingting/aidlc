---
name: zh-copy-review
description: Review and rewrite the Chinese (zh-CN) text of an AIDLC deck — slide text, speaker notes and Demo Studio strings — so it reads like natural native Chinese instead of translated English. Use after adding or changing Chinese strings, or when asked whether the 中文 is 通顺/地道/符合母语习惯.
---

# Chinese copy review for the decks

The user wants plain, natural Chinese: what a native-speaking engineer would say in a talk. No
translationese, no invented jargon, no exaggerated metaphors or marketing tone. Accuracy matters as much
as fluency — never change technical meaning to make a sentence smoother.

## 1. Collect every Chinese string

```bash
python .github/skills/zh-copy-review/scripts/extract_zh.py <deck>              # full list -> /tmp/zh-review/<deck>.md
python .github/skills/zh-copy-review/scripts/extract_zh.py <deck> --flags-only # quick hint list
```

The list covers `ZH_TEXT_MAP` (slide text), `ZH_DEMO_TEXT_MAP` and `ZH_DEMO_LAUNCHERS` (Demo Studio) in
`presentation/src/i18n.py`, and the Chinese speaker notes `note(s, '...')` in `presentation/src/build_pptx.py`,
each with `file:line`. Flags are hints only; read everything, including unflagged entries.

## 2. What to look for

| Problem | Before (real examples) | After |
|---|---|---|
| Buzzwords and translated jargon | 落地建议与交流 · 宿主 · 锚定整行 | 接下来怎么做 · 使用入口 · 准确匹配整行 |
| Literal translation of English idioms | 检查项：从便宜到聪明 · 诚实地对比 · 让检查项说真话 | 检查项：从简单规则到模型评分 · 客观比较两个版本 · 把检查项写准确 |
| Abstract nouns where Chinese uses verbs | 检查项的翻转 vs 评分模型的偏好 | 检查结果变化 vs 评分模型偏好 |
| Stiff adverbs from English | 只读地点评评测文件 | 只审阅评测文件 |
| Overclaiming or vague conclusions | 修复是真的，但还不显著 | 确实有改善，但样本太少，还没有统计显著性 |
| Same idea, different words across slides | 基线 / 原版 / 旧版本 混用 | pick one per meaning and use it everywhere |
| Typos and missing words | 第二个演示测参考仓库 | 第二个演示测试的是参考仓库 |
| Broken word order from string concatenation | 运行第 1 (`'运行第 '+n`) | 运行第 1 步 — map the whole JS expression in `ZH_DEMO_TEXT_MAP` |

Also check:
- Sentences that follow English order with long chains of 的; split them.
- Speaker notes should sound spoken: short sentences, 我们/大家, no slide-text abbreviations.
- Use full-width punctuation in Chinese sentences (，。：；？！“”（）); keep half-width inside code,
  commands, file names and English product names. Put a space between Chinese and English words or numbers
  (Copilot 会话, 5 个用例) as the existing decks do.
- Keep product and technical names in English: Skill, Agent, MCP, Copilot, token, PR, CI, prompt/judge only
  if already used that way on screen. Do not translate code, commands, flags or file names.
- Terms that must stay consistent inside a deck: decide once (for example 评测, 检查项, 模型评分, 基线,
  候选版本, 工作台) and keep them.

## 3. Edit

- Slide strings: change the Chinese value in `ZH_TEXT_MAP` only; the English key must stay identical to the
  text in `build_pptx.py`.
- Notes: edit the `note(...)` text in `build_pptx.py`. If the slide layout changed (for example code moved
  from the left to the top), fix position words in both Chinese notes and `EN_NOTES`.
- Studio: edit `ZH_DEMO_TEXT_MAP`; if a test asserts a Chinese string, update the test to the new wording.
- Do not shorten text by dropping information. If a title gets too long, rephrase.

## 4. Verify

```bash
python <deck>/build.py --target presentation    # fails if a title now wraps to two lines
python <deck>/build.py --target test
python .github/skills/deck-authoring/scripts/screenshot.py <deck> --all --lang zh --sheet
```

Look at the contact sheets for overflow and awkward line breaks, and open the Studio (button on the demo
slides) to check dynamic labels such as the run button. Report the main changes to the user as a short
before → after list.
