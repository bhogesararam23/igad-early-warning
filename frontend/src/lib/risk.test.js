import assert from 'node:assert/strict';
import { test } from 'node:test';
import { countLevels, daysOld, filterAlerts, sortAlerts } from './risk.js';

const alert = (name, country, hazard_type, risk_level) => ({
  hazard_type,
  risk_level,
  raw_context: { location_name: name, country },
});
const alerts = [
  alert('Wau', 'South Sudan', 'drought', 'moderate'),
  alert('Juba', 'South Sudan', 'flood', 'extreme'),
  alert('Gulu', 'Uganda', 'drought', 'moderate'),
];
const names = (items) => items.map((item) => item.raw_context.location_name);

test('alerts are sorted by severity, then name', () => {
  assert.deepEqual(names(sortAlerts(alerts)), ['Juba', 'Gulu', 'Wau']);
  assert.deepEqual(names(alerts), ['Wau', 'Juba', 'Gulu']);
});

test('filters combine, and empty filters keep everything', () => {
  assert.equal(filterAlerts(alerts, {}).length, 3);
  assert.deepEqual(names(filterAlerts(alerts, { country: 'South Sudan', hazard: 'drought' })), ['Wau']);
  assert.deepEqual(filterAlerts(alerts, { country: 'Uganda', level: 'extreme' }), []);
});

test('counts include every level', () => {
  const counts = countLevels([{ overall_level: 'high' }, { overall_level: 'high' }, { overall_level: 'low' }]);
  assert.deepEqual(counts, { extreme: 0, high: 2, moderate: 0, low: 1, unknown: 0 });
});

test('data age is counted in whole days', () => {
  assert.equal(daysOld('2026-12-15', new Date(2026, 11, 15, 23)), 0);
  assert.equal(daysOld('2026-12-15', new Date(2027, 0, 1, 1)), 17);
});
