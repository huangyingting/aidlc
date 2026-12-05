# 自己训练一个 HyDRA 式路由器

这个目录按 GitHub HyDRA 论文（[arXiv:2605.17106](https://arxiv.org/abs/2605.17106)）的方法，提供一套完整的流程：用 Copilot SDK 生成训练数据，训练一个 ModernBERT 模型，预测每个请求在 **推理（reasoning）、代码生成（code_gen）、调试（debugging）、工具调用（tool_use）** 四个方面需要多强的能力，再从模型列表里选出能满足要求、价格最低的模型。

模型的能力和价格写在 `profiles.yaml` 里，不在模型权重里。以后增加、下线模型或者调价，只改配置，不用重新训练。

## 和论文的对应关系

| 环节 | 论文做法 | 本目录 |
|---|---|---|
| 输入 | 7 个特征标记 + 当前用户消息，最多 512 个 token | `signals.py`：轮次、报错、文件、URL、命令、代码、短消息 |
| 标注 | 便宜模型和强模型各回答一次，评分模型按四个维度打 1–5 分，交换 A/B 位置再评一次取平均 | `collect.py`：通过 Copilot SDK 调用，默认 `gpt-6-luna` / `gpt-6.2-sol`，评分用 `gpt-6.1-terra` |
| 标签 | `r_k = max(0, 强模型得分 − 便宜模型得分) / 5`，强模型没有优势的维度就是 0 | `labels.py` |
| 依赖仓库的请求 | 每个维度固定标 0.8，偏向强模型 | 提示词里标 `needs_repo: true`，不调用模型 |
| 模型 | ModernBERT-base，`[CLS]` → dropout 0.1 → 4 个 sigmoid 输出 | `train.py` |
| 训练 | 加权二元交叉熵；5 轮、batch 32、学习率 2e-5、余弦调度 + 10% 预热、权重衰减 0.01 | `train.py` 默认参数与论文一致 |
| 路由 | 差距 `Σ w_k·max(0, r_k − c_k)` ≤ τ 的模型里选最便宜的；都不满足时选差距最小的 | `routing.py`、`predict.py` |
| 模型能力 | 用公开评测分数换算，再映射到预测分数的常见范围 | `profiles.py`：默认用评分结果 `c_k = (s_k − 1) / 4`，也可以用 `--manual` 填评测分数 |
| 评估 | 质量保持率 QR、节省成本 CS、误选率 Mis | `evaluate.py`：用评分结果代替任务是否完成，调整 τ 看取舍 |

## 准备

需要 Python 3.11+，并已登录 GitHub Copilot（`copilot` 命令行能正常使用即可）。

```text
cd auto-routing/router
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # 收集数据
pip install -r requirements-train.txt      # 训练（有 GPU 时按 PyTorch 官网安装对应版本）
python -m unittest discover -s tests       # 不调用模型，不需要 PyTorch
```

## 使用步骤

```text
# 1. 先用离线模拟跑通流程（不调用模型）
python -m hydra_router.collect --mock --out data/mock.jsonl

# 2. 准备提示词：prompts/seed.jsonl 有 40 条中英文示例；再按 11 类场景 × 语言批量生成
python -m hydra_router.make_prompts --per-cell 8 --langs en zh

# 3. 收集标签：先跑 50 条看看效果和用量，再放开
python -m hydra_router.collect --prompts prompts/seed.jsonl prompts/generated.jsonl --limit 50
python -m hydra_router.collect --prompts prompts/seed.jsonl prompts/generated.jsonl

# 4. 训练（按 id 固定划分训练 / 验证 / 测试 = 80 / 10 / 10）
python -m hydra_router.train --out runs/v1

# 5. 生成模型能力配置，并用测试集评估不同 τ 下的质量和成本
python -m hydra_router.profiles --pred runs/v1/pred_test.jsonl
python -m hydra_router.evaluate --pred runs/v1/pred_test.jsonl

# 6. 对单个请求打分并选模型
python -m hydra_router.predict --run runs/v1 --profiles profiles.yaml "修复 WebSocket 重连里的竞态问题"
```

说明：

- 每条提示词需要 `id` 和 `prompt`，可选 `lang`、`category`、`needs_repo`、`history`（之前的对话，最多取 10 轮）。
- `collect.py` 只追加写入，中断后重跑会跳过已完成的提示词；失败的写到 `labeled.errors.jsonl`。每条结果保存了两个模型的回答、token 用量、两次评分和理由，方便抽查。
- 想让路由池里不止两个模型，在 `config.yaml` 的 `extra_models` 里加模型。每个模型每条提示词多 1 次回答和 2 次评分，`profiles.py` 会为它们算出能力值。
- 收集时会把当前账号可用模型的价格存到 `data/models.json`，`profiles.py` 和 `evaluate.py` 用它算成本。
- 生成回答时关闭了所有内置工具，模型不会读写文件或运行命令。需要命令或文件的任务，模型会写出打算怎么做，评分模型按这个评“工具调用”维度。

## 用量估算

每条提示词（不含 `needs_repo`）调用 4 次模型：两次回答、两次评分。实测 SDK 自带的系统提示约 3,200 个输入 token，所以一句话的问题也要按每次约 3–4 千个输入 token 估算；评分调用还要加上两份回答的长度。小范围试跑时，6 条提示词用时约 35 秒（并发 3）。

论文用了约 5 万条标注数据。建议先做 300–500 条的试点，看三件事：标签分布是否合理（不要几乎全是 0）、两次评分选出的胜者是否一致（`winner_agreement`）、`evaluate.py` 里是否存在比“总用强模型”便宜很多、质量又差不多的 τ。

## 和论文的差别

- **数据来源**：论文用的是真实的 Copilot 使用记录（用户同意后、已脱敏）。这里用人工和模型生成的提示词，分布和真实流量会有差距；如果有自己产品的真实请求，效果会好得多。
- **依赖仓库的请求**：论文对一部分公开仓库还原了代码上下文。这里只给固定标签 0.8。
- **工具调用**：回答时没有真实执行工具，这个维度只能评“计划得对不对”。论文里工具调用也是最难校准的维度。
- **模型能力**：论文用公开评测分数换算。这里默认用评分结果，只能覆盖你实际收集过的模型；可以用 `--manual` 换成评测分数。
- **评估**：论文用 SWE-Bench 等任务实际是否完成来算 QR。这里用评分结果近似，正式使用前最好再用带测试的任务（例如 GitHub Copilot Evals / Vally）验证一次。
- **只有一个评分模型**：建议抽几百条做人工复核，看评分是否可靠。

## 使用条款

批量调用 Copilot 生成训练数据之前，请先确认你的 Copilot 套餐条款、模型提供方条款和公司内部规定是否允许。只用提示词和评分结果训练路由器，风险低于用回答内容训练生成模型，但仍需确认。`data/`、`runs/`、`profiles.yaml` 和生成的提示词默认不提交到 git。
