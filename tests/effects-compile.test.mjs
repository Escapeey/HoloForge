// effect.json → shader 编译器的 Node 测试（不依赖 three / 浏览器）。
// 运行：node tests/effects-compile.test.mjs
// 覆盖：仓库内全部特效包编译通过、GLSL 结构自检、契约负面用例必须报错。
import {readFile, readdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import {compileEffect, validateEffect, EffectError} from '../demo/src/effects/compile.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const EFFECTS = path.join(ROOT, 'effects');
let pass = 0, fail = 0;

function check(name, fn) {
  try { fn(); pass++; console.log(`  ok   ${name}`); }
  catch (err) { fail++; console.error(`  FAIL ${name}\n       ${err.message}`); }
}
function assert(cond, msg) { if (!cond) throw Error(msg); }

// GLSL 结构自检：括号配平（剔除注释后统计），且不含未替换的模板占位符。
function glslSanity(name, src) {
  assert(typeof src === 'string' && src.length > 0, `${name} 为空`);
  assert(!/\$\{|\{\{/.test(src), `${name} 含未替换占位符`);
  const clean = src.replace(/\/\/[^\n]*/g, '').replace(/\/\*[\s\S]*?\*\//g, '');
  // 数值字面量不允许多个小数点（v0.1.1 回归：f() 已带小数点，模板再补 "." 会生成 "105.0."）
  assert(!/\d\.\d*\./.test(clean), `${name} 含非法数值字面量（多个小数点）`);
  assert(!/\.\./.test(clean), `${name} 含 ".."`);
  for (const [o, c] of [['{', '}'], ['(', ')'], ['[', ']']]) {
    const n = clean.split(o).length - clean.split(c).length;
    assert(n === 0, `${name} 括号不配平：'${o}' 差 ${n}`);
  }
}

const packs = [];
const dirs = (await readdir(EFFECTS, {withFileTypes: true})).filter(d => d.isDirectory()).map(d => d.name).sort();
for (const id of dirs) {
  const raw = JSON.parse(await readFile(path.join(EFFECTS, id, 'effect.json'), 'utf8'));
  packs.push({id, raw});
}
assert(packs.length > 0, 'effects/ 下没有特效包');

console.log(`特效包（${packs.length} 个）编译：`);
for (const {id, raw} of packs) {
  check(`${id} 校验+编译`, () => {
    const {errors, warnings} = validateEffect(raw);
    assert(errors.length === 0, `errors: ${errors.join('; ')}`);
    assert(warnings.length === 0, `warnings: ${warnings.join('; ')}`);
    const c = compileEffect(raw);
    assert(c.id === id, `编译产物 id=${c.id} ≠ ${id}`);
    assert(c.gold.length === 3 && c.gold.every(v => v >= 0 && v <= 1), 'gold 非 [0..1]³');
    for (const k of ['strength', 'radius', 'threshold'])
      assert(Number.isFinite(c.bloom[k]), `bloom.${k} 非数值`);
    for (const k of ['vertex', 'front', 'edge', 'back']) glslSanity(`${id}.${k}`, c[k]);
    // front 必须声明全部图层采样器与动态 uniform（main.js 的绑定契约）
    for (const s of ['tSubject', 'tBackground', 'tText', 'tLine', 'tBack', 'tFrame'])
      assert(c.front.includes(s), `front 缺少采样器 ${s}`);
    for (const u of ['uTime', 'uFoil', 'uView', 'uScale', 'uDepth', 'uBgDepth', 'uSafeScale', 'uSafeOffset'])
      assert(c.front.includes(u) || c.vertex.includes(u), `缺少 uniform ${u}`);
    assert(c.back.includes('uBackPrint'), 'back 缺少 uBackPrint');
    // three 输出链 include 必须保留（与旧 viewer 像素对齐的关键）
    for (const k of ['front', 'edge', 'back']) {
      assert(c[k].includes('#include <tonemapping_fragment>'), `${k} 缺少 tonemapping include`);
      assert(c[k].includes('#include <colorspace_fragment>'), `${k} 缺少 colorspace include`);
    }
  });
}

const base = packs.find(p => p.id === 'classic-holo')?.raw ?? packs[0].raw;
const clone = () => structuredClone(base);
const mustFail = (name, mutate, expectMsgPart) => check(`拒绝：${name}`, () => {
  const raw = clone();
  mutate(raw);
  let threw = null;
  try { compileEffect(raw); } catch (err) { threw = err; }
  assert(threw instanceof EffectError, '未抛出 EffectError');
  assert(Array.isArray(threw.errors) && threw.errors.length > 0, 'EffectError.errors 为空');
  if (expectMsgPart) assert(threw.errors.some(e => e.includes(expectMsgPart)), `errors 未提及 "${expectMsgPart}"：${threw.errors.join('; ')}`);
});

console.log('契约负面用例：');
mustFail('schema ≠ 1', r => { r.schema = 2; }, 'schema');
mustFail('缺少 foil', r => { delete r.foil; }, 'foil');
mustFail('非法颜色', r => { r.gold = '#gggggg'; });
mustFail('ramp 逆序', r => { r.foil.ramp = [[0, '#ffffff'], [0.3, '#ff0000'], [0.2, '#00ff00'], [1, '#0000ff']]; });
mustFail('ramp 首尾不为 0/1', r => { r.foil.ramp = [[0.1, '#ffffff'], [1, '#000000']]; });
mustFail('未知 field.type', r => { r.foil.field.type = 'vortex'; });
mustFail('未知 blend', r => { r.foil.blend = 'multiply'; });
mustFail('缺少 opacity.subject', r => { delete r.foil.opacity.subject; });
mustFail('opacity 越界', r => { r.foil.opacity.background = 1.5; });
mustFail('未知 text.mode', r => { r.text.mode = 'emboss'; });
mustFail('未知 glint 类型', r => { r.glints.push({type: 'flare'}); });
mustFail('lineGlow.follows 无 sweep', r => {
  r.glints = [{type: 'lineGlow', color: '#ffffff', range: [0.06, 0.25], gain: 0.2, follows: 'sweep'}];
}, 'sweep');
mustFail('lineGlow.range 逆序', r => {
  const lg = r.glints.find(g => g.type === 'lineGlow');
  if (!lg) throw Error('基准包无 lineGlow');
  lg.range = [0.3, 0.1];
});
mustFail('intensity default 越界', r => { r.intensity.default = 2; r.intensity.max = 1.2; });
mustFail('缺少 edge', r => { delete r.edge; }, 'edge');
mustFail('缺少 back.paper', r => { delete r.back.paper; });
mustFail('border.at 越界', r => { r.back.border = {at: 0.9, color: 'foil', level: 0.8}; });
mustFail('非法 id', r => { r.id = 'Bad_ID'; }, 'id');

console.log('缺省与告警：');
check('最小合法包补默认值', () => {
  const raw = clone();
  delete raw.intensity; delete raw.gold; delete raw.bloom; delete raw.text; delete raw.glints;
  const c = compileEffect(raw);
  assert(c.intensity.default >= c.intensity.min && c.intensity.default <= c.intensity.max, 'intensity 默认值越界');
  assert(c.gold.length === 3, 'gold 默认值缺失');
  for (const k of ['vertex', 'front', 'edge', 'back']) glslSanity(`minimal.${k}`, c[k]);
});
check('未知顶层键产生 warning 而非 error', () => {
  const raw = clone();
  raw.experimental = {whatever: true};
  const {errors, warnings} = validateEffect(raw);
  assert(errors.length === 0, `不应报错：${errors.join('; ')}`);
  assert(warnings.some(w => w.includes('experimental')), '未告警未知键');
});

console.log(`\n${pass} 通过，${fail} 失败`);
process.exit(fail ? 1 : 0);