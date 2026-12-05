# Lab 1：让检查项说真话

## 目标

给一个“生成发布说明”的任务写检查项。Agent 读取 `fixtures/backlog.json`，只能列出已完成的工作，格式是 `- ID: 标题`。正确答案只有一行：

```text
- PM-101: Validate work-item updates
```

`starter/graders.yaml` 里只有一个检查项：输出里出现 `PM-101` 就算通过。这正是第 13 页讲的“替代指标”：下面三种错误回答也都会通过。

| 用例 | 候选回答 | 应该 |
|---|---|---|
| `correct-answer` | `- PM-101: Validate work-item updates` | 通过 |
| `lists-open-work` | 把未完成的 PM-102 也列了进去 | 失败 |
| `not-completed-narration` | `PM-101 was not completed, so there are no release notes.` | 失败 |
| `wrong-title` | `- PM-101: Validate updates` | 失败 |

验证器使用 Vally 的 `mock` 执行器：它不调用模型，只把提示词原样当作 Agent 的输出，所以整个实验不花钱，结果每次都一样。

这个实验也是演示工作台里的 **Demo 4**：在第 27 页点击右上角按钮即可逐步回放；在本机 Live Bridge（`npm --prefix demo run demo:web`）下，第 1 步检查的就是你正在修改的 `starter/graders.yaml`。

## 步骤

1. 先安装运行器（只需一次）：

   ```text
   npm --prefix demo install
   ```

2. 运行验证，看看现在的检查项错在哪里：

   ```text
   npm --prefix demo run lab:check -- labs/lab-01-honest-checks/starter/graders.yaml
   ```

3. 修改 `starter/graders.yaml`，完成三个 `TODO`。可用的检查项见 [Vally 检查项目录](https://microsoft.github.io/vally/reference/graders/)，这里用 `output-matches`、`output-not-contains`、`output-not-matches` 就够了。每个检查项需要唯一的 `name`。
4. 重新运行验证，直到四个用例都判断正确。卡住时可以看 `hints/graders.anchored.yaml`，它完成了第一个 `TODO`，能判对 3 个。
5. 对照 `solution/graders.yaml`，思考下面的问题：
   - 为什么正则要用 `(?m)^…$` 锚定整行，而不是只查 `PM-101`？
   - “不能出现 PM-102”和“不能出现‘没完成’之类的说法”分别防的是哪种错误？
   - 只看文字的检查还有什么证明不了？（提示：输入文件有没有被改动、Agent 调用了哪些工具。）

## 额外挑战

- 再加一个用例：回答正确但多了一句解释。你希望它通过还是失败？改检查项让结果符合你的要求。
- 把这些检查项放进 `demo/evals/` 下的一份新评测，换成 `executor: copilot-sdk`，再加上 `tool-calls` 检查，用真实的 Agent 跑一次。

## 验证参考答案

```text
npm --prefix demo run lab:check -- labs/lab-01-honest-checks/solution/graders.yaml
```

也可以一次看完三个阶段（起始 → 提示 → 参考答案）：

```text
npm --prefix demo run demo:lab
```
