import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "plugins/graph-run/skills/graph-run/scripts/vendor_tier.py"


def load():
    spec = importlib.util.spec_from_file_location("vendor_tier", MOD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestVendorTier(unittest.TestCase):
    def test_frontier_unique_hardest_uses_ultra(self):
        assigned = load().assign({
            "role": "ARCHITECT",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "low", "depth": "deep"},
            "axes_ext": {"task_family": "architecture", "role": "ARCHITECT"},
        })
        self.assertEqual(assigned["model"], "opus")
        self.assertEqual(assigned["effort"], "ultra")

    def test_frontier_hard_uses_max(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "mid", "depth": "deep"},
            "axes_ext": {"task_family": "implementation", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "gpt-5.6-sol")
        self.assertEqual(assigned["effort"], "max")

    def test_frontier_one_hard_axis_uses_high(self):
        assigned = load().assign({
            "role": "EVALUATOR",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "low", "depth": "mid"},
            "axes_ext": {"task_family": "evaluation", "role": "EVALUATOR"},
        })
        self.assertEqual(assigned["model"], "grok-4.6")
        self.assertEqual(assigned["effort"], "high")

    def test_mid_design_uses_sonnet_not_fable(self):
        assigned = load().assign({
            "role": "ARCHITECT",
            "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
            "axes_ext": {"task_family": "architecture", "role": "ARCHITECT"},
        })
        self.assertEqual(assigned["model"], "sonnet")
        self.assertEqual(assigned["effort"], "medium")
        self.assertIn("cheapest", assigned["reason"])

    def test_economy_model_does_not_auto_take_low_effort(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "low", "volume": "low", "depth": "shallow"},
            "axes_ext": {"task_family": "extraction", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "haiku")
        self.assertEqual(assigned["effort"], "medium")

    def test_structured_local_fill_uses_sonnet(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
            "axes_ext": {"task_family": "extraction", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "sonnet")
        self.assertEqual(assigned["effort"], "medium")

    def test_bulk_extraction_may_use_low_effort(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "low", "volume": "high", "depth": "shallow"},
            "axes_ext": {"task_family": "extraction", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "gemini-2.5-flash")
        self.assertEqual(assigned["effort"], "low")

    def test_hard_mid_design_uses_sonnet_high_not_fable(self):
        assigned = load().assign({
            "role": "ARCHITECT",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "low", "depth": "mid"},
            "axes_ext": {"task_family": "architecture", "role": "ARCHITECT"},
        })
        self.assertEqual(assigned["model"], "sonnet")
        self.assertEqual(assigned["effort"], "high")

    def test_high_stakes_evaluator_is_cheapest_different_eye_not_always_grok(self):
        assigned = load().assign({
            "role": "EVALUATOR",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "low", "depth": "deep"},
            "axes_ext": {"task_family": "evaluation", "role": "EVALUATOR"},
        }, producer_model="opus")
        self.assertNotEqual(assigned["model"], "opus")
        self.assertEqual(assigned["model"], "gemini-2.5-pro")
        self.assertEqual(assigned["effort"], "high")

    def test_evaluator_skips_producer_model_even_if_that_was_cheapest(self):
        assigned = load().assign({
            "role": "EVALUATOR",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "low", "depth": "deep"},
            "axes_ext": {"task_family": "evaluation", "role": "EVALUATOR"},
        }, producer_model="gemini-2.5-pro")
        self.assertNotEqual(assigned["model"], "gemini-2.5-pro")
        self.assertEqual(assigned["model"], "sonnet")
        self.assertEqual(assigned["effort"], "high")

    def test_low_stakes_evaluator_is_cheapest_other_eye(self):
        assigned = load().assign({
            "role": "EVALUATOR",
            "axes": {"verifiable": "yes", "failcost": "low", "volume": "low", "depth": "shallow"},
            "axes_ext": {"task_family": "evaluation", "role": "EVALUATOR"},
        }, producer_model="haiku")
        self.assertNotEqual(assigned["model"], "haiku")
        self.assertEqual(assigned["model"], "gemini-2.5-flash")

    def test_hard_implementation_uses_sol(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "high", "volume": "mid", "depth": "deep"},
            "axes_ext": {"task_family": "implementation", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "gpt-5.6-sol")

    def test_normal_implementation_uses_gpt56_terra(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
            "axes_ext": {"task_family": "implementation", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["model"], "gpt-5.6-terra")
        self.assertEqual(assigned["effort"], "medium")

    def test_scaffold_uses_luna_at_medium_effort(self):
        assigned = load().assign({
            "role": "INTEGRATOR",
            "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "shallow"},
            "axes_ext": {"task_family": "implementation", "role": "INTEGRATOR"},
        })
        self.assertEqual(assigned["model"], "gpt-5.6-luna")
        self.assertEqual(assigned["effort"], "medium")

    def test_imagegen_stays_on_codex_mcp(self):
        assigned = load().assign({
            "role": "IMPLEMENTER",
            "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "shallow"},
            "axes_ext": {"task_family": "imagegen", "role": "IMPLEMENTER"},
        })
        self.assertEqual(assigned["vendor"], "codex")
        self.assertEqual(assigned["tool"], "imagegen")
        self.assertEqual(assigned["model"], "gpt-5.6-luna")

    def test_sol_low_is_not_cheaper_than_terra_medium_when_both_can(self):
        mod = load()
        sol = mod.estimate_usd("gpt-5.6-sol", "low")
        terra_med = mod.estimate_usd("gpt-5.6-terra", "medium")
        terra_high = mod.estimate_usd("gpt-5.6-terra", "high")
        self.assertLess(terra_med["usd"], sol["usd"])
        self.assertAlmostEqual(terra_high["usd"], sol["usd"], places=4)
        picked = mod.cheapest_of([
            ("gpt-5.6-sol", "low"),
            ("gpt-5.6-terra", "medium"),
            ("gpt-5.6-terra", "high"),
        ])
        self.assertEqual(picked["model"], "gpt-5.6-terra")
        self.assertEqual(picked["effort"], "medium")

    def test_opus_low_vs_sonnet_max_depends_on_sonnet_list_price(self):
        mod = load()
        opus = mod.estimate_usd("claude-opus-5", "low")
        sonnet_intro_max = mod.estimate_usd("claude-sonnet-5", "max", as_of="2026-08-26")
        sonnet_std_max = mod.estimate_usd("claude-sonnet-5", "max", as_of="2026-09-01")
        sonnet_intro_high = mod.estimate_usd("claude-sonnet-5", "high", as_of="2026-08-26")
        self.assertLess(sonnet_intro_high["usd"], opus["usd"])
        self.assertLess(opus["usd"], sonnet_intro_max["usd"])
        self.assertLess(opus["usd"], sonnet_std_max["usd"])
        picked = mod.cheapest_of([
            ("claude-opus-5", "low"),
            ("claude-sonnet-5", "max"),
        ], as_of="2026-08-26")
        self.assertEqual(picked["model"], "claude-opus-5")
        self.assertEqual(picked["effort"], "low")

    def test_fable_costs_more_than_opus_so_mid_design_is_not_fable(self):
        mod = load()
        self.assertGreater(
            mod.estimate_usd("claude-fable-5", "low")["usd"],
            mod.estimate_usd("claude-opus-5", "high")["usd"],
        )

    def test_cross_vendor_mid_work_picks_cheapest_capable_not_frontier(self):
        mod = load()
        picked = mod.cheapest_of([
            ("gpt-5.6-sol", "low"),
            ("gpt-5.6-terra", "high"),
            ("claude-opus-5", "low"),
            ("claude-sonnet-5", "max"),
            ("grok-4.6", "high"),
            ("gemini-2.5-pro", "low"),
            ("gemini-2.5-flash", "high"),
        ], as_of="2026-08-26")
        self.assertEqual(picked["model"], "gemini-2.5-flash")
        self.assertEqual(picked["effort"], "high")
        grok = mod.estimate_usd("grok-4.6", "high")
        terra = mod.estimate_usd("gpt-5.6-terra", "high")
        self.assertLess(grok["usd"], terra["usd"])


if __name__ == "__main__":
    unittest.main()
