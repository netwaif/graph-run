import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class TestMeta(unittest.TestCase):
    def test_marketplace_points_to_plugin(self):
        m = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(m["name"], "graph-run")
        p = m["plugins"][0]
        self.assertEqual(p["name"], "graph-run")
        self.assertEqual(p["source"], "./plugins/graph-run")
        self.assertTrue((ROOT / p["source"] / ".claude-plugin/plugin.json").exists())

    def test_plugin_json_fields(self):
        pj = json.loads((ROOT / "plugins/graph-run/.claude-plugin/plugin.json").read_text())
        for k in ("name", "version", "description", "author"):
            self.assertIn(k, pj)
        self.assertEqual(pj["name"], "graph-run")

    def test_agents_marketplace_mirror(self):
        a = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        self.assertEqual(a["plugins"][0]["source"]["path"], "./plugins/graph-run")

if __name__ == "__main__":
    unittest.main()
