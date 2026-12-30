import assert from 'node:assert/strict';
import { test } from 'node:test';
import { convertMeasure, formatFraction, parseMeasure } from '../../frontend/js/measure.js';

test('parses mixed numbers, fractions, decimals and glued units', () => {
  assert.deepEqual(parseMeasure('1 1/2 cups'), { qty: 1.5, unit: 'cup', tail: '' });
  assert.deepEqual(parseMeasure('400g'), { qty: 400, unit: 'g', tail: '' });
  assert.deepEqual(parseMeasure('1/2 tsp'), { qty: 0.5, unit: 'tsp', tail: '' });
  assert.deepEqual(parseMeasure('2.5 tbs'), { qty: 2.5, unit: 'tbsp', tail: '' });
  assert.deepEqual(parseMeasure('½ cup chopped'), { qty: 0.5, unit: 'cup', tail: 'chopped' });
});

test('unitless and unparseable measures', () => {
  assert.deepEqual(parseMeasure('3 large'), { qty: 3, unit: null, tail: 'large' });
  assert.equal(parseMeasure('Juice of 1 lemon'), null);
  assert.equal(parseMeasure(''), null);
  assert.equal(parseMeasure(undefined), null);
});

test('drops duplicated alternate units like 200g/7oz', () => {
  assert.deepEqual(parseMeasure('200g/7oz'), { qty: 200, unit: 'g', tail: '' });
});

test('formats fractions', () => {
  assert.equal(formatFraction(1.5), '1½');
  assert.equal(formatFraction(0.333), '⅓');
  assert.equal(formatFraction(2), '2');
  assert.equal(formatFraction(0.99), '1');
  assert.equal(formatFraction(12.4), '12');
});

test('scales without changing the system', () => {
  assert.equal(convertMeasure('400g', 'metric', 2), '800 g');
  assert.equal(convertMeasure('1 1/2 cups', 'imperial', 2), '3 cups');
  assert.equal(convertMeasure('3 large', 'metric', 0.5), '1½ large');
});

test('metric <-> imperial', () => {
  assert.equal(convertMeasure('1 cup', 'metric'), '240 ml');
  assert.equal(convertMeasure('8 oz', 'metric'), '225 g');
  assert.equal(convertMeasure('2 lb', 'metric'), '905 g'); // 907 g, rounded to the nearest 5
  assert.equal(convertMeasure('500g', 'imperial'), '1.1 lb');
  assert.equal(convertMeasure('100g', 'imperial'), '3.5 oz');
  assert.equal(convertMeasure('500ml', 'imperial'), '2⅛ cups');
});

test('rolls up to larger metric units', () => {
  assert.equal(convertMeasure('1500g', 'metric'), '1.5 kg');
  assert.equal(convertMeasure('1200ml', 'metric'), '1.2 l');
});

test('spoons are universal and left alone', () => {
  assert.equal(convertMeasure('2 tbs', 'metric'), '2 tbsp');
  assert.equal(convertMeasure('1 tsp', 'imperial', 3), '3 tsp');
});

test('anything unparseable is returned as-is', () => {
  assert.equal(convertMeasure('pinch', 'metric', 3), 'pinch');
  assert.equal(convertMeasure('  to taste ', 'imperial'), 'to taste');
  assert.equal(convertMeasure(undefined), '');
});
