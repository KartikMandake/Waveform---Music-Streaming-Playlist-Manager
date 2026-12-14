import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const source = readFileSync(new URL('../apps/web/src/listener/palette.ts', import.meta.url), 'utf8');
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } });
const { paletteForMood, interpolateColor } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`);
const red = [1, 0, 0], blue = [0, 0, 1];
assert.deepEqual(interpolateColor(red, blue, -1), red);
assert.deepEqual(interpolateColor(red, blue, 2), blue);
const middle = interpolateColor(red, blue, .5);
// Reference OKLab midpoint, distinct from an sRGB component average.
[.55044, .32562, .63650].forEach((value, index) => assert.ok(Math.abs(middle[index] - value) < .0001));
for (let step = 0; step <= 100; step++) {
  const color = interpolateColor(red, blue, step / 100);
  assert.ok(color.every(value => Number.isFinite(value) && value >= 0 && value <= 1));
}
const calm = paletteForMood({ valence: .7, energy: .2 });
const bright = paletteForMood({ valence: .7, energy: .9 });
const intense = paletteForMood({ valence: .2, energy: .9 });
assert.notDeepEqual(calm, bright);
assert.notDeepEqual(bright, intense);
assert.deepEqual(paletteForMood({ valence: .55, energy: .65 }), bright);
console.log('PASS palette categories, boundaries, OKLab reference midpoint, interpolation bounds');
