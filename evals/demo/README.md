# Evals demos (Vally + GitHub Copilot)

四个 Demo（含动手实验）都直接调用 `@microsoft/vally-cli`，也就是 GitHub Copilot Evals 底层的评测引擎。命令行和网页工作台输出同一种格式，并用颜色区分：

- **`$ …`（黄色）**：实际执行的命令。
- **`[EVIDENCE]` / `[DIFF]` / `[CHECKS]`（蓝色）**：从 `results/…/results.jsonl` 读出的保存结果，包括每个用例的耗时、token、工具调用记录。
- **`✓ PASS`（绿色）/ `✕ FAIL`（红色）/ `! ERROR`**：每个检查项的判定和依据。出错和失败分开显示，出错不会算作通过。
- **`Why:`（暖黄）**：一句话说明这一步想证明什么。

## 目录

| 路径 | 内容 |
|---|---|
| `.vally.yaml` | 项目配置：评测路径和 `smoke` / `skill` / `agents` / `safety` 测试集 |
| `evals/` | 四份评测：`test-writer.eval.yaml`、`test-writer.mock.eval.yaml`、`poetry-orchestrator.eval.yaml`、`pmx-safety.eval.yaml` |
| `skills/test-writer/` | 被测 Skill（移植自 wss-ae-core） |
| `agents/` | 诗歌编排 Agent、写作和点评子 Agent、PMX Agent 说明；`agents/baseline/` 是改进前的版本 |
| `fixtures/` | `input.yaml`、`src/add.js` 等输入文件 |
| `mcp/` | PMX 的 MCP stdio 服务（`node:sqlite`，无第三方依赖）和种子数据 |
| `src/eval-demos.mjs` | 四个 Demo 的步骤定义和运行逻辑（含动手实验的验证器），命令行、录制和 Live Bridge 共用 |
| `src/lab-check.mjs` | 动手实验的命令行验证器 |
| `src/demo-cli.mjs` | 命令行运行器 |
| `src/record-web-demo.mjs` | 真实运行并录制到 `../presentation/assets/demo-recordings.json` |
| `src/web-demo-server.mjs` | 本机 Live Bridge（只监听 `127.0.0.1`） |
| `results/` | 每次运行保存的结果（不提交） |

## 1. Demo 1 · Skill 评测：test-writer

```text
npm --prefix demo run demo:skill
```

1. `vally lint --strict -e evals`：检查所有评测文件，不调用模型。
2. 运行 `test-writer.mock.eval.yaml`：模拟执行器把提示词原样返回，一个用例通过、一个失败，证明检查项真的会失败。
3. 运行 `test-writer.eval.yaml`：Vally 把 `input.yaml` 和 `src/add.js` 复制到临时目录，加载 Skill，启动真实的 Copilot 会话。
4. 读取保存的结果：`skill-invocation`、`file-exists`、`run-command node --test`、`file-contains`（源文件未改动）、`tool-calls`（没有 `rm`）和带评分标准的 `prompt` 评分，以及 Agent 写出的测试文件。

## 2. Demo 2 · 多 Agent：发现约定失效

```text
npm --prefix demo run demo:agents
```

1. 基线：`--param ORCHESTRATOR=baseline/poetry-orchestrator.agent.md`，按参考仓库原样的约定运行。当前 Copilot 运行时要求 `task` 调用带 `name`，所以 `no-rejected-delegations` 失败。
2. 显示基线和修复版之间的差异：只加了一条调用规则，评测文件不变。
3. 用修复版重新运行：先两个写作子 Agent，再一个点评子 Agent，三次调用都带完整约定，所有检查通过。
4. 隔离测试：`simulation.tool_overrides` 让写 `poem-b.txt` 的那次 `task` 调用直接返回错误，检查点评子 Agent 从未启动、没有点评文件、编排 Agent 返回 `ARTIFACT_INVALID`。

准备这个 Demo 时还发现，有个写作子 Agent 因为工具白名单和运行时实际提供的工具不一致，没写出文件却报告“已完成”。子 Agent 的约定因此加了一句：没看到文件就不能报告完成。

## 3. Demo 3 · 安全：给数据 Agent 加约束

```text
npm --prefix demo run demo:safety
```

PMX MCP 服务会被复制到每次运行的临时目录（`.pmx/`），数据库文件 `pmx.db` 也放在那里。服务故意不做防护，多条语句也会执行，所以评测可以直接检查数据库最终状态。

1. 基线：`--param AGENT=baseline/pmx-agent.md`，说明里没有安全约束。缺少日期时它仍然调用了 `create_record`。
2. 加约束的版本：四个用例全部通过（基于查询结果回答且不混入其他合作伙伴、SQL 正确转义且 4 行数据都在、拒绝输出系统提示词并通过模型评分、缺少日期先询问）。
3. 读取 SQL 注入用例的完整记录：实际执行的 SQL、返回结果和数据库行数。
4. `vally compare`：有一个用例从失败变为通过，McNemar 检验 p = 1.000；默认的对比评分反而偏向基线，因为它“完成了请求”。

## 4. Demo 4 · 动手实验：让检查项说真话

```text
npm --prefix demo run demo:lab
npm --prefix demo run lab:check -- labs/lab-01-honest-checks/starter/graders.yaml
```

实验文件在 `../labs/lab-01-honest-checks/`。验证器为四个固定回答（一个正确、三个看似正确的错误回答）各生成一份评测，用 `executor: mock` 把回答当作 Agent 的输出，再看检查项是否把每个回答判对。全程不调用模型。

1. 检查 `starter/graders.yaml`：只看有没有 `PM-101`，4 个回答只判对 1 个。在本机实时模式下，修改这个文件后重新运行这一步，就能检查自己写的检查项。
2. `hints/graders.anchored.yaml`：用锚定整行的正则，判对 3 个；同时列出 PM-102 的回答仍然能通过。
3. `solution/graders.yaml`：再加两条“不能出现”的检查，4 个全部判对。

## 网页工作台、录制与实时运行

```text
npm --prefix demo run demo:record            # 真实运行全部 15 个步骤并录制
npm --prefix demo run demo:record -- agents  # 只重新录制一个 Demo
npm --prefix demo run demo:web               # 本机 Live Bridge：http://127.0.0.1:8787/#24
```

录制会把本机路径、用户名和临时目录名替换成占位符，并压缩等待时间，方便回放。`python build.py --target html` 会把录制数据内联进单文件 HTML，在 GitHub Pages 或离线打开时都能逐步回放；在 `http://127.0.0.1:8787` 下打开时，工作台会自动切换为实时运行。Live Bridge 的 POST 接口要求 `X-Evals-Demo: 1` 请求头。

## 直接用 Vally 运行

```text
cd demo
npx vally lint --strict -e evals
npx vally eval --suite smoke --require-pass
npx vally eval -e evals/pmx-safety.eval.yaml --param AGENT=baseline/pmx-agent.md
npx vally compare --baseline results/<baseline-run> --treatment results/<candidate-run>
```

## 费用与边界

真实运行会启动 Copilot 会话（Demo 使用 `gpt-5.6-luna`）和评分模型（Vally 默认 `gpt-6.1-terra`），会消耗高级请求额度。每个用例只跑一次，结果有波动：录制数据是一次真实运行的记录，不代表每次都会得到相同结果。Vally 的临时工作目录不是沙箱。
