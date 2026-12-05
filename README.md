# AIDLC learning kits

一个仓库里放三套“AI Agent 开发”主题的学习资料。每套资料是根目录下的一个独立文件夹，里面有幻灯片源码、Demo 代码和动手实验；双语 PPTX 和单文件 HTML 网页都是从源码构建出来的产物。三套资料共用一份幻灯片框架 `deckkit`，修改一次，所有 deck 都能用上。

| 资料 | 主题 | 目录 |
|---|---|---|
| Auto-routing LLMs | 如何为每个任务自动选择合适的模型，以 Microsoft Copilot 为例 | [auto-routing/](auto-routing/README.md) |
| Guardrails with Sandboxing | 用 Microsoft Execution Containers (MXC) 把 Agent 限制在安全范围内 | [mxc/](mxc/README.md) |
| Trust, but verify: evals for Copilot agents | 用 GitHub Copilot Evals 和 Vally 测试 Skill、自定义 Agent 和 MCP 工具 | [evals/](evals/README.md) |

## 目录结构

```text
AIDLC/
├─ build.py                 # 统一构建：全部 deck、Pages 导航页和全部测试
├─ requirements.txt         # Python 依赖（所有 deck 共用）
├─ run.sh / run.bat         # 安装依赖并完整构建
├─ packages/deckkit/        # 共用的幻灯片框架
│  ├─ deck_pptx.py          #   install()：主题、tb()/rect()/header() 等辅助函数、版面检查、PPTX 写入
│  ├─ deck_html.py          #   install()：单文件 HTML、讲者工具栏、备注浮层、快捷键、工作台外壳
│  ├─ cli.py                #   每个 deck 的 build.py 都调用它
│  └─ tests/                #   框架的通用测试
├─ auto-routing/ mxc/ evals/   # 每套资料一个文件夹，结构相同：
│  ├─ build.py              # 本套资料的构建入口（几行配置）
│  ├─ presentation/src/     # 幻灯片内容、文案翻译、Demo 工作台
│  ├─ presentation/assets/  # 图片和 Demo 录制数据
│  ├─ demo/                 # Demo 代码（各自独立的 npm 项目）
│  ├─ labs/                 # 动手实验（mxc、evals）
│  └─ dist/                 # 构建产物：pptx/、html/（讲者版）、pages/（公开版）
├─ dist/site/               # 组装好的 GitHub Pages 网站（构建产物，不提交）
└─ .github/workflows/pages.yml
```

## 快速开始

需要 Python 3.9+；运行 Demo 需要 Node.js（各 deck 的要求见其 README）。

```text
python -m pip install -r requirements.txt
python build.py                                   # 全部 deck、全部内容
python build.py --deck evals --target html        # 只构建一个 deck 的网页
python build.py --target test                     # deckkit 和每个 deck 的测试
```

`--target` 可选 `all`、`presentation`（PPTX + HTML）、`pptx`、`html`、`demo`、`test`。也可以进入某个资料目录（如 `evals/`）运行 `python build.py`，效果相同。

产物位置：

- PPTX：`<deck>/dist/pptx/`（英文版和中文版）
- 讲者版 HTML（含讲者备注和工作台快捷键）：`<deck>/dist/html/index.html` 与 `index.zh.html`
- GitHub Pages 公开版：每个 deck 先输出到自己的 `<deck>/dist/pages/`（含 `zh/`）；根目录的 `build.py` 再把它们和导航页一起复制到 `dist/site/`，这个文件夹就是要发布的整个网站

## GitHub Pages

`.github/workflows/pages.yml` 在每次推送到 `main` 时先运行全部测试，再生成 `dist/site/` 并部署；Pull Request 只运行测试和构建，不部署。每个文件夹单独对应一个地址，第 1 页的二维码会自动指向它：

| 页面 | 地址 |
|---|---|
| 导航页 | https://huangyingting.github.io/aidlc/ |
| auto-routing | https://huangyingting.github.io/aidlc/auto-routing/ （中文：https://huangyingting.github.io/aidlc/auto-routing/zh/） |
| mxc | https://huangyingting.github.io/aidlc/mxc/ （中文：https://huangyingting.github.io/aidlc/mxc/zh/） |
| evals | https://huangyingting.github.io/aidlc/evals/ （中文：https://huangyingting.github.io/aidlc/evals/zh/） |

地址按 git 远程仓库 `origin`（`github.com/huangyingting/aidlc`）推算；也可以用 `--pages-url` 或环境变量 `PAGES_URL` 指定。首次发布时，在仓库的 **Settings → Pages → Source** 中选择 **GitHub Actions**。

## 共用框架 deckkit

每个 deck 的 `build_pptx.py` 只写幻灯片内容，开头这样接入框架：

```python
from deckkit import deck_pptx as kit

kit.install(globals(), appear_groups={6: (5, range(2, 32, 5))})
tb(s, x, y, cx, 'Title', size=29.5, bold=True)   # tb()、rect()、header()、note() 等直接可用
```

`build_html.py` 定义本 deck 的工作台（`LIVE_DEMO`、`STUDIO_JS`）和几项设置（标题、启动按钮、逐项出现的幻灯片），再调用 `deck_html.install(globals())`。需要的设置写在 `packages/deckkit/_html_core.py` 开头。

框架代码会装进各 deck 自己的模块里，所以每个 deck 的幻灯片和备注互不影响，测试也可以直接替换某个 deck 的数据。evals 用到的 `code_panel()`、`shot()`、`chip()`、`callout()` 也在框架里，其他 deck 可以直接使用。

目前 mxc 和 evals 的 PPTX 与 HTML 都使用 deckkit；auto-routing 的 PPTX 使用 deckkit，HTML 仍是它自己的版本（字体、样式和工作台不同）。迁移框架时，三个 deck 的 HTML 输出与迁移前逐字节一致，PPTX 的幻灯片、备注和动画也完全相同。

## Demo

每个 deck 的 `demo/` 是独立的 npm 项目，依赖和 Node.js 版本各不相同（例如 mxc 依赖带原生模块的 `@microsoft/mxc-sdk`，要求 Node.js 24.21+），所以没有合并成 npm workspace。`python build.py --target demo` 会依次在每个 deck 中安装依赖并做静态检查。

## Copilot Skills

`.github/skills/` 里有三个给 Copilot 用的 skill，把这个仓库里常做的事情写成了固定步骤：

| Skill | 用途 |
|---|---|
| [deck-authoring](.github/skills/deck-authoring/SKILL.md) | 新建一套资料，或增改页面、讲者备注、中文文字、演示工作台和录制；附截图脚本，用来核对中英文页面 |
| [hand-drawn-illustration](.github/skills/hand-drawn-illustration/SKILL.md) | 用 Azure OpenAI 图片模型生成统一画风的手绘插图（Azure CLI 登录 Entra ID，不用密钥），并放到幻灯片上 |
| [zh-copy-review](.github/skills/zh-copy-review/SKILL.md) | 检查中文是否自然通顺；附脚本，一次列出某套资料的全部中文和可能的问题 |

## 历史记录

auto-routing 和 mxc 原本是独立仓库（github.com/huangyingting/auto-routing、github.com/huangyingting/mxc），它们的提交历史都已通过 `git subtree` 保留在 `auto-routing/` 和 `mxc/` 下（`git log --follow` 或 `git log -- mxc/` 可以查看）。
