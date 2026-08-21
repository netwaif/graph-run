import subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SK = ROOT / "plugins/graph-run/skills/graph-run"
sys.path.insert(0, str(SK / "scripts"))
from scaffold import scaffold, DEFAULTS  # noqa: E402

class TestTemplate(unittest.TestCase):
    def test_scaffolded_script_passes_dry_check(self):
        tmp = Path(tempfile.mkdtemp())
        scaffold(tmp, "t1", dict(DEFAULTS))
        r = subprocess.run(["bash", str(SK / "scripts/check_script.sh"), str(tmp / ".claude/workflows/t1.js")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_template_carries_all_blocks(self):
        src = (SK / "templates/workflow.template.js").read_text()
        for fn in ("verdictSchema", "routeByFailClass", "withRetry", "dedupBy", "fanoutByData", "reportDropped"):
            self.assertIn(f"function {fn}", src)
        self.assertNotIn("import ", src)

    def test_checklist_has_section_skeleton(self):
        md = (SK / "templates/checklist.md").read_text()
        for h in ("## 산출물", "## 판정 출력", "## fail_class"):
            self.assertIn(h, md)

    def test_inlined_blocks_match_canonical(self):
        """workflow.template.js에 인라인된 6개 블록이 templates/blocks.js(정본)와
        동작이 동일한지 확인한다. 템플릿 파일에서 블록 섹션 텍스트를 추출해
        new Function으로 평가한 뒤, blocks.js에서 import한 정본과 여러 입력에
        대해 결과를 deep-compare한다(둘 다 순수 함수라 결정적)."""
        blocks_js = SK / "templates/blocks.js"
        tmpl_js = SK / "templates/workflow.template.js"
        node_script = _PARITY_SCRIPT \
            .replace("__BLOCKS_JS__", blocks_js.as_uri()) \
            .replace("__TEMPLATE_JS__", str(tmpl_js).replace("\\", "\\\\").replace("'", "\\'"))
        tmp = Path(tempfile.mkdtemp())
        script_path = tmp / "parity_check.mjs"
        script_path.write_text(node_script, encoding="utf-8")
        r = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("MATCH", r.stdout)


_PARITY_SCRIPT = r"""
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as canonical from '__BLOCKS_JS__';

const tmplSrc = readFileSync('__TEMPLATE_JS__', 'utf8');
const startMarker = '// ── 블록(정본: templates/blocks.js';
const endMarker = '// ── 본문 ──';
const startIdx = tmplSrc.indexOf(startMarker);
const endIdx = tmplSrc.indexOf(endMarker);
if (startIdx === -1 || endIdx === -1) throw new Error('block markers not found in template');
const afterHeaderNl = tmplSrc.indexOf('\n', startIdx);
const blockSrc = tmplSrc.slice(afterHeaderNl + 1, endIdx);

const inlined = new Function(
  blockSrc + '\nreturn { verdictSchema, routeByFailClass, withRetry, dedupBy, fanoutByData, reportDropped };'
)();

// 1. verdictSchema
assert.deepStrictEqual(inlined.verdictSchema({ x: { type: 'string' } }), canonical.verdictSchema({ x: { type: 'string' } }));
assert.deepStrictEqual(inlined.verdictSchema(), canonical.verdictSchema());

// 2. routeByFailClass
const passV = { pass: true };
assert.deepStrictEqual(inlined.routeByFailClass(passV, {}, null), canonical.routeByFailClass(passV, {}, null));
const failV = { pass: false, fail_class: 'style' };
const handlers = { style: (v) => ({ handled: 'style', notes: v.notes }) };
assert.deepStrictEqual(inlined.routeByFailClass(failV, handlers, null), canonical.routeByFailClass(failV, handlers, null));
const fallback = (v) => ({ fb: v.fail_class });
assert.deepStrictEqual(inlined.routeByFailClass(failV, {}, fallback), canonical.routeByFailClass(failV, {}, fallback));
assert.deepStrictEqual(inlined.routeByFailClass(failV, {}, null), canonical.routeByFailClass(failV, {}, null));

// 3. withRetry
async function flakyFn(attempt) {
  if (attempt < 2) return { pass: false, fail_class: 'x', notes: 'n' + attempt };
  return { pass: true, notes: 'ok' };
}
assert.deepStrictEqual(await inlined.withRetry(flakyFn, { cap: 3 }), await canonical.withRetry(flakyFn, { cap: 3 }));

async function alwaysFail() { return { pass: false, fail_class: 'z', notes: 'no' }; }
assert.deepStrictEqual(await inlined.withRetry(alwaysFail, { cap: 2 }), await canonical.withRetry(alwaysFail, { cap: 2 }));

// 4. dedupBy
const items = [{ k: 1, v: 'a' }, { k: 1, v: 'b' }, { k: 2, v: 'c' }];
assert.deepStrictEqual(inlined.dedupBy(items, x => x.k), canonical.dedupBy(items, x => x.k));

// 5. fanoutByData
const fdata = [1, 2, 3, 4];
const pred = (x) => x % 2 === 0;
const mk = (x, i) => ({ x, i });
assert.deepStrictEqual(inlined.fanoutByData(fdata, pred, mk), canonical.fanoutByData(fdata, pred, mk));

// 6. reportDropped
const logsA = []; const logsB = [];
inlined.reportDropped('lbl', 5, 3, (m) => logsA.push(m));
canonical.reportDropped('lbl', 5, 3, (m) => logsB.push(m));
assert.deepStrictEqual(logsA, logsB);
const logsC = []; const logsD = [];
inlined.reportDropped('lbl', 5, 5, (m) => logsC.push(m));
canonical.reportDropped('lbl', 5, 5, (m) => logsD.push(m));
assert.deepStrictEqual(logsC, logsD);

console.log('MATCH');
"""

if __name__ == "__main__":
    unittest.main()
