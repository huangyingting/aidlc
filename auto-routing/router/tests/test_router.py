import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from hydra_router import DIMS
from hydra_router.backend import MockBackend
from hydra_router.collect import collect, read_jsonl
from hydra_router.evaluate import evaluate
from hydra_router.labels import JudgeVerdict, capability, debias, requirement_labels, winner_agreement
from hydra_router.metrics import dimension_metrics
from hydra_router.profiles import build
from hydra_router.routing import ModelProfile, Profiles, compensate_weights, load_profiles, normalize, route, save_profiles
from hydra_router.signals import flags, model_input

CFG = {"cheap": "cheap-m", "strong": "strong-m", "judge": "judge-m", "extra_models": [], "repo_default": 0.8}


def verdict(a, b, winner="tie"):
    return JudgeVerdict(a=dict(zip(DIMS, a)), b=dict(zip(DIMS, b)), winner=winner, quality_gap="none", rationale="")


class SignalTests(unittest.TestCase):
    def test_flags_detect_error_file_url_command_code_and_short(self):
        text = "Running `npm test` fails: TypeError in src/app.ts, see https://x.dev/1\n```js\nconst a = 1;\n```"
        f = flags(text)
        self.assertTrue(all(f[k] for k in ("err", "file", "url", "cmd", "code")))
        self.assertFalse(f["short"])
        self.assertTrue(flags("谢谢")["short"])
        self.assertTrue(flags("Go 程序报错了")["err"])

    def test_model_input_has_fixed_prefix_then_message(self):
        self.assertEqual(model_input("  hi  ", turns=3), "[tc=2-3 err=0 file=0 url=0 cmd=0 code=0 short=1] hi")


class LabelTests(unittest.TestCase):
    def test_labels_use_position_debiased_strong_minus_cheap_over_five(self):
        cheap_first = verdict((2, 1, 3, 1), (5, 1, 4, 1), "B")   # A=cheap, B=strong
        strong_first = verdict((4, 1, 3, 1), (3, 1, 3, 1), "A")  # A=strong, B=cheap
        s = debias(cheap_first, strong_first)
        self.assertEqual(s["cheap"]["reasoning"], 2.5)
        self.assertEqual(s["strong"]["reasoning"], 4.5)
        labels = requirement_labels(s["cheap"], s["strong"])
        self.assertEqual(labels, {"reasoning": 0.4, "code_gen": 0.0, "debugging": 0.1, "tool_use": 0.0})
        self.assertTrue(winner_agreement(cheap_first, strong_first))
        self.assertEqual(capability({"reasoning": 5, "code_gen": 1, "debugging": 3, "tool_use": 2})["debugging"], 0.5)

    def test_cheap_beating_strong_gives_zero_not_negative(self):
        self.assertEqual(requirement_labels({k: 5.0 for k in DIMS}, {k: 1.0 for k in DIMS}), {k: 0.0 for k in DIMS})


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.profiles = Profiles(
            models=[ModelProfile("cheap", 1.0, {"reasoning": 0.2, "code_gen": 0.6, "debugging": 0.2, "tool_use": 0.2}),
                    ModelProfile("mid", 5.0, {"reasoning": 0.5, "code_gen": 0.5, "debugging": 0.5, "tool_use": 0.5}),
                    ModelProfile("strong", 20.0, {k: 0.8 for k in DIMS})],
            weights={k: 1.0 for k in DIMS}, tau=0.05)

    def test_picks_cheapest_model_within_tau(self):
        self.assertEqual(route({"reasoning": 0.1, "code_gen": 0.5, "debugging": 0.1, "tool_use": 0.0}, self.profiles)[0], "cheap")
        self.assertEqual(route({"reasoning": 0.45, "code_gen": 0.3, "debugging": 0.4, "tool_use": 0.1}, self.profiles)[0], "mid")

    def test_surplus_on_one_dimension_does_not_cover_a_deficit(self):
        req = {"reasoning": 0.5, "code_gen": 0.0, "debugging": 0.0, "tool_use": 0.0}
        self.assertEqual(route(req, self.profiles)[0], "mid")  # cheap's code_gen surplus does not help
        self.assertEqual(route(req, self.profiles, tau=0.31)[0], "cheap")

    def test_fails_open_to_least_shortfall_and_respects_health(self):
        req = {k: 0.95 for k in DIMS}
        self.assertEqual(route(req, self.profiles)[0], "strong")
        self.assertEqual(route(req, self.profiles, healthy=["cheap", "mid"])[0], "mid")

    def test_normalize_pins_pool_extremes_to_band_and_weights_keep_total(self):
        band = {"reasoning": (0.1, 0.5), "code_gen": (0.0, 0.4), "debugging": (0.0, 0.2), "tool_use": (0.0, 0.2)}
        caps = normalize({"a": {k: 0.2 for k in DIMS}, "b": {k: 0.9 for k in DIMS}}, band)
        self.assertEqual(caps["a"]["reasoning"], 0.1)
        self.assertEqual(caps["b"]["reasoning"], 0.5)
        w = compensate_weights({k: 1.0 for k in DIMS}, band)
        self.assertAlmostEqual(sum(w.values()), 4.0)
        self.assertGreater(w["debugging"], w["reasoning"])  # narrower band -> larger weight

    def test_profiles_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            save_profiles(Path(d) / "p.yaml", self.profiles)
            loaded = load_profiles(Path(d) / "p.yaml")
        self.assertEqual([m.id for m in loaded.models], ["cheap", "mid", "strong"])
        self.assertEqual(loaded.tau, 0.05)


class PipelineTests(unittest.TestCase):
    PROMPTS = [
        {"id": "p1", "prompt": "Why is this design slow? explain the trade-offs"},
        {"id": "p2", "prompt": "Write a function to parse dates"},
        {"id": "p3", "prompt": "Fix this error: Traceback ... KeyError"},
        {"id": "p4", "prompt": "hello there"},
        {"id": "p5", "prompt": "Refactor our service", "needs_repo": True},
    ]

    def run_collect(self, out, prompts, backend=None):
        backend = backend or MockBackend("strong-m", {"cheap-m": {"input": 10, "output": 50},
                                                      "strong-m": {"input": 200, "output": 1000}})
        stats = asyncio.run(collect(backend, CFG, prompts, out, concurrency=2, log=lambda *_: None))
        return stats, backend

    def test_collect_labels_resumes_and_skips_model_calls_for_repo_prompts(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "labeled.jsonl"
            stats, backend = self.run_collect(out, self.PROMPTS)
            self.assertEqual(stats, {"ok": 5, "failed": 0})
            self.assertEqual(backend.calls, 4 * 4)  # 2 generations + 2 judge calls, none for the repo prompt
            rows = {r["id"]: r for r in read_jsonl(out)}
            self.assertEqual(rows["p5"]["labels"], {k: 0.8 for k in DIMS})
            self.assertIn(rows["p3"]["labels"]["debugging"], (0.4, 0.6))
            self.assertEqual(rows["p3"]["labels"]["code_gen"], 0.0)
            self.assertEqual(rows["p4"]["labels"], {k: 0.0 for k in DIMS})
            self.assertTrue(rows["p1"]["input"].startswith("[tc=1 "))
            self.assertTrue((Path(d) / "models.json").exists())
            _, again = self.run_collect(out, self.PROMPTS)
            self.assertEqual(again.calls, 0)

    def test_failed_prompts_are_recorded_not_written(self):
        class Broken(MockBackend):
            async def judge(self, *a, **k):
                raise TimeoutError("judge timed out")

        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "labeled.jsonl"
            stats, _ = self.run_collect(out, self.PROMPTS[:2], Broken("strong-m"))
            self.assertEqual(stats, {"ok": 0, "failed": 2})
            self.assertFalse(out.exists())
            self.assertIn("judge timed out", (Path(d) / "labeled.errors.jsonl").read_text())

    def test_profiles_and_evaluation_from_collected_data(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "labeled.jsonl"
            self.run_collect(out, self.PROMPTS)
            profiles, meta = build(out, Path(d) / "models.json", None, None, 10, 90, 0.75, 0.05)
            self.assertEqual([m.id for m in profiles.models], ["cheap-m", "strong-m"])
            self.assertEqual(meta["source"]["judged_prompts"], 4)
            rows = read_jsonl(out)
            oracle_preds = {r["id"]: r["labels"] for r in rows}
            report = evaluate(rows, oracle_preds, profiles, json.loads((Path(d) / "models.json").read_text()))
            self.assertEqual(report["n"], 4)
            self.assertEqual(report["baselines"]["oracle"]["QR"], 100.0)
            self.assertEqual(report["baselines"]["always strong-m"]["CS"], 0.0)
            self.assertLess(report["baselines"]["always cheap-m"]["QR"], 100.0)


class MetricTests(unittest.TestCase):
    def test_perfect_predictions(self):
        gold = np.array([[0.1, 0.2, 0.0, 0.6], [0.5, 0.0, 0.3, 0.1], [0.7, 0.4, 0.6, 0.0]])
        m = dimension_metrics(gold, gold)
        self.assertEqual(m["mean_mae"]["value"], 0.0)
        self.assertAlmostEqual(m["reasoning"]["spearman"], 1.0)
        self.assertEqual(m["tool_use"]["acc@0.5"], 1.0)


if __name__ == "__main__":
    unittest.main()
