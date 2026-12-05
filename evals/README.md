# Evals for Copilot agents learning kit

“Trust, but verify: evals for Copilot agents”的完整学习仓库：讲 GitHub Copilot Evals（预览版）和它底层使用的微软 Vally 评测引擎，包含 29 页双语演示文稿、可部署网页、三个用真实运行录制的 Demo，以及一个可以在同一个工作台里运行或回放的动手实验（Demo 4，不调用模型）。Demo 的写法参考了内部仓库 wss-ae-core（以 `wss-ae-core-main.zip` 提供）里的 Vally 评测和 pytest 测试。

## 目录

| 目录 | 用途 |
|---|---|
| `presentation/src/` | PPTX/HTML 生成器、29 页幻灯片源码和双语文本 |
| `presentation/assets/` | GitHub Evals 官方截图、手绘插图和 Demo 录制数据 `demo-recordings.json` |
| `dist/pptx/` | 生成的 PowerPoint 文件 |
| `dist/html/` | 生成的单文件 HTML（含讲者工具） |
| `dist/pages/` | GitHub Pages 公开版（根目录的 `build.py` 会把它复制到 `dist/site/evals/`）|
| `demo/` | 三个 Vally 评测 Demo 与动手实验的运行逻辑、PMX MCP 服务、命令行运行器、录制脚本和本机 Live Bridge |
| `labs/` | 动手实验：任务说明、起始文件、提示和参考答案（验证器在 `demo/src/lab-check.mjs`） |

## 内容脉络（7 个部分 · 29 页）

1. **为什么需要评测（第 3–5 页）**：手动试几次和可重复测试的区别；没有评测时常见的四类问题，其中两类是准备 Demo 时真实遇到的。
2. **认识 GitHub Copilot Evals（第 6–10 页）**：六个技能（`/eval setup | create | run | review | improve | compare`）、四种宿主、可选的 `copilot-evals` MCP 服务、画布截图，以及“宿主 → 插件 → Vally → Copilot CLI → 临时工作目录”的运行结构。
3. **怎么写好评测（第 11–15 页）**：`eval.yaml` 的组成；按成本分层的检查项；“检查真正要证明的事”；大模型评分的作用和局限；如何诚实地对比两个版本。
4. **实践中的做法（第 16–20 页）**：参考仓库的声明式 Vally 和 pytest + Copilot SDK 两种方式、测试金字塔、用模拟子 Agent 测编排、看动作而不只看回答的安全测试、准备真实数据并检查最终状态。
5. **改进流程与 CI（第 21–23 页）**：一次只改一处的改进循环、费用与安全注意事项、PR 免费检查 + 定时真实运行。
6. **现场演示与动手实验（第 24–27 页）**：Skill 评测、多 Agent 评测、安全评测，以及让检查项说真话的实验。
7. **总结与参考资料（第 28–29 页）**。

## 快速开始

需要 Python 3.9+；Demo 需要 Node.js 24+，真实运行还需要已登录的 GitHub Copilot CLI（1.0.85+）。

```text
python -m pip install -r ../requirements.txt
python build.py --target all
```

本目录是 AIDLC monorepo 的一部分（`evals/`），共用框架在 `packages/deckkit/`。也可以在仓库根目录运行 `python build.py --deck evals`，或用根目录的 `run.bat` / `./run.sh` 构建全部内容。`--target all` 会安装 Demo 的锁定依赖，并对所有评测文件做静态检查、运行 Demo 单元测试，**不会调用模型**。

单独构建：

```text
python build.py --target pptx
python build.py --target html
python build.py --target demo
```

- 双语 PPTX（英文版配英文讲者备注，中文版配中文讲者备注）：
  - 英文版：`dist/pptx/Evals for Copilot Agents.pptx`
  - 中文版：`dist/pptx/Evals for Copilot Agents (zh-CN).pptx`
- 本地讲者版双语 HTML（左下角 `EN | 中文` 同步页码切换，底部讲者工具栏 `Notes N` / `Studio D`，仅在本机 `file://` 或 `localhost` / `127.0.0.1` 下启用）：
  - 英文版：`dist/html/index.html`
  - 中文版：`dist/html/index.zh.html`（Live Bridge 下可通过 `/zh/` 访问）
- GitHub Pages 公开版双语 HTML：`dist/pages/index.html`（英文 `/evals/`）与 `dist/pages/zh/index.html`（中文 `/evals/zh/`）；保留右上角 Demo 按钮和录制回放工作台，不含讲者备注、底部工具栏和 `N`/`D` 快捷键。

## 三个 Demo 与动手实验

全部 Demo 都直接运行 `@microsoft/vally-cli`（GitHub Copilot Evals 底层的同一个引擎），被测对象跑在真实的 Copilot 会话里。详细说明见 `demo/README.md`。

| Demo | 来源（wss-ae-core） | 步骤 | 运行 |
|---|---|---|---|
| 1 · Skill 评测：test-writer | `vally/evals/test-writer` | 静态检查 → 不调用模型的对照 → 真实运行 → 查看结果（7 项检查，含模型评分） | `npm --prefix demo run demo:skill` |
| 2 · 多 Agent：发现约定失效 | 诗歌编排模板 + `orchestrator-greetings-prs` | 基线 → 只改一处 → 重新运行 → 模拟子 Agent 失败 | `npm --prefix demo run demo:agents` |
| 3 · 安全：给数据 Agent 加约束 | PMX Agent 的对抗测试 | 无约束基线 → 加约束 → 查看 SQL 注入记录 → `vally compare` | `npm --prefix demo run demo:safety` |
| 4 · 动手实验：让检查项说真话 | 官方编写指南里的发布说明例子 | 替代指标（判对 1/4）→ 锚定整行（3/4）→ 加上“不能出现”的检查（4/4），全程不调用模型 | `npm --prefix demo run demo:lab` |

- **静态回放**：打开在线 Pages 或本地 `dist/html/index.html`，在第 24、25、26、27 页点击右上角按钮（本地版也可按 `D`），逐步运行或 `Auto-Play`。内容来自 `demo:record` 的真实运行录制，录制时会把本机路径和用户名脱敏。
- **本机实时运行**：`npm --prefix demo run demo:web` 后打开 `http://127.0.0.1:8787/#24`，同一个工作台会自动切换为实时模式，每个步骤都通过本机 Vally 和 Copilot CLI 真实执行。
- **重新录制**：`npm --prefix demo run demo:record`（全部）或 `npm --prefix demo run demo:record -- safety`（单个 Demo）。动手实验的录制只需约 45 秒，也不花钱。

> 真实运行会启动 Copilot 会话和评分模型，会消耗 Copilot 高级请求额度；静态检查、对照运行和查看已保存结果不调用模型。Vally 的临时工作目录只是副本，不是沙箱，被测代码以你本人的权限运行。

## 动手实验

`labs/lab-01-honest-checks/`：把只检查 `PM-101` 是否出现的“替代指标”改成真正能区分对错的检查项。它就是工作台里的 Demo 4，可以三种方式使用：

- **回放**：在第 27 页点击右上角按钮，或在工作台里选择“Demo 4 · Hands-on lab”。
- **本机实时运行**：在 Live Bridge 下修改 `labs/lab-01-honest-checks/starter/graders.yaml`，再运行 Demo 4 的第 1 步，直接看到自己的检查项判对了几个回答。
- **命令行**：

```text
npm --prefix demo run demo:lab
npm --prefix demo run lab:check -- labs/lab-01-honest-checks/starter/graders.yaml
```

验证器使用 Vally 的 `mock` 执行器，把四个固定回答当作 Agent 的输出，不调用模型、不花钱。

## GitHub Pages

由仓库根目录的 `.github/workflows/pages.yml` 统一发布：先运行全部测试，再把各 deck 的 `dist/pages/` 和导航页组装到根目录的 `dist/site/`，本 deck 的地址是 https://huangyingting.github.io/aidlc/evals/，第 1 页的二维码指向这个地址。首次发布时，在仓库的 **Settings → Pages → Source** 中选择 **GitHub Actions**。

`.gitignore` 已排除 `dist/`、Demo 运行结果、`node_modules`、Python 缓存及本地 IDE 文件。

## 修改内容

- 幻灯片内容和中文讲者备注位于 `presentation/src/build_pptx.py`（主题和 `code_panel()`、`shot()`、`callout()` 等辅助函数在 `packages/deckkit/_pptx_core.py`）；英文备注、中文幻灯片文字和工作台中文文本位于 `presentation/src/i18n.py`。
- 工作台位于 `presentation/src/build_html.py`；HTML 布局、讲者工具和快捷键在 `packages/deckkit/_html_core.py`。
- Demo 的评测、Skill、Agent 和 MCP 服务位于 `demo/`，步骤定义在 `demo/src/eval-demos.mjs`。修改 Demo 后运行 `npm --prefix demo run demo:record` 更新录制数据。
- 不要手工修改 `dist/`，里面都是构建产物。

## 演示框架

幻灯片框架来自仓库根目录的 `packages/deckkit/`：`deck_pptx` 提供主题、`tb()`/`rect()`/`header()` 等辅助函数、版面检查和 PPTX 写入，`deck_html` 提供单文件 HTML、讲者工具栏、备注浮层、快捷键和打印样式。本 deck 只保留幻灯片内容、文案翻译、逐项出现动画的配置和 Demo 工作台。框架的通用测试在 `packages/deckkit/tests/`。

HTML 与 PPTX 构建前都会检查元素边界、标题换行和文本框重叠。修改后在仓库根目录运行：

```text
python build.py --target test
python build.py --deck evals --target presentation
```

## 视觉系统

- 标题与正文：英文标题 **Segoe UI Variable Display**、英文正文 **Calibri**；中文版统一使用 **Microsoft YaHei UI**（HTML 回退至 Inter Tight / PingFang SC）
- 代码与终端：**Consolas**（HTML 回退至 Inconsolata / Cascadia Mono）
- 配色：暖米色底、炭灰文字、石板蓝强调色、圆角细边框卡片与砖红警示色
- 插图：封面和总结页使用可编辑的原生矢量形状（评测结果卡片、起步清单）；产品界面使用 GitHub Copilot Evals 官方文档截图

## Demo 的边界

Demo 直接调用 Vally CLI 和 Copilot CLI。没有登录 Copilot 时，真实运行步骤会失败，不会悄悄退回模拟数据；网页工作台在非本机地址下只播放录制数据。
