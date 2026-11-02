import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { buildSync } from 'esbuild';
import { formatValue, formatNumber, normalizeUnit, unitLabel } from '../src/lib/format.js';

// Compile the actual JSX module so pure selection and gap logic are tested
// without a browser or a separate implementation of the chart's behavior.
const compiled = buildSync({
  entryPoints: [fileURLToPath(new URL('../src/components/Chart.jsx', import.meta.url))],
  bundle: true, write: false, platform: 'node', format: 'cjs', external: ['react'], loader: { '.css': 'empty' },
}).outputFiles[0].text;
const chartModule = { exports: {} };
new Function('require', 'module', 'exports', compiled)(createRequire(import.meta.url), chartModule, chartModule.exports);
const { nearestPointAtTime, lineSegments } = chartModule.exports;

test('return and weight units from API display as percentages, not raw decimals', () => {
  assert.equal(formatValue(0.025, 'decimal return'), '2.5%');
  assert.equal(formatValue(-0.12, 'percent'), '-12%');
  assert.equal(formatValue(0.005, 'decimal weight'), '0.5%');
  assert.equal(formatValue(0.003, 'decimal monthly rate'), '0.3%');
});

test('financial values preserve millions without multiplying again', () => {
  assert.equal(formatValue(1234.5, '$ millions / quarter'), '$1,234.5m');
  assert.equal(formatValue(42, 'usd_m'), '$42m');
  assert.equal(formatValue(123.4, 'index, start = 100'), '123.4');
  assert.equal(unitLabel('index'), 'INDEX');
  assert.equal(unitLabel('index, start = 100'), 'TOTAL-RETURN INDEX · BASE 100');
});

test('missing values remain visibly missing and are distinct from zero', () => {
  for (const value of [null, undefined, '', Number.NaN, Infinity]) assert.equal(formatValue(value, 'percent'), '—');
  assert.equal(formatValue(0, 'percent'), '0%');
  assert.equal(formatNumber(null), '—');
  assert.equal(formatValue('C0012', 'number'), 'C0012');
  assert.equal(normalizeUnit('analysts'), 'integer');
});

test('comparison source selection follows the closest visible line, not legend order', () => {
  const series = [
    { id: 'upper', points: [{ time: 1, value: 100 }, { time: 2, value: 150 }] },
    { id: 'lower', points: [{ time: 1, value: 10 }, { time: 2, value: null }] },
  ];
  assert.equal(nearestPointAtTime(series, 1, 12).series.id, 'lower');
  assert.equal(nearestPointAtTime(series, 1, 95).series.id, 'upper');
  assert.equal(nearestPointAtTime(series, 2, 12).series.id, 'upper');
  assert.equal(nearestPointAtTime(series, 1).series.id, 'upper');
  assert.equal(nearestPointAtTime(series, 3, 100), null);
});

test('explicit missing observations split lines instead of interpolating through gaps', () => {
  const segments = lineSegments([{ time: 1, value: 10 }, { time: 2, value: null }, { time: 3, value: 20 }], x => x, y => y);
  assert.deepEqual(segments, [['1.00,10.00'], ['3.00,20.00']]);
});
