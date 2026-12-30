// Parse, scale and convert TheMealDB measure strings such as "1 1/2 cups", "400g" or "2 tbs".
// Pure functions only, so they are easy to unit test (see tests/js/measure.test.mjs).

const VULGAR = { '½': 1 / 2, '¼': 1 / 4, '¾': 3 / 4, '⅓': 1 / 3, '⅔': 2 / 3, '⅛': 1 / 8 };
const V = Object.keys(VULGAR).join('');

// canonical unit -> [kind, size in base unit (g for mass, ml for volume)]
const UNITS = {
  g: ['mass', 1], kg: ['mass', 1000], oz: ['mass', 28.3495], lb: ['mass', 453.592],
  ml: ['vol', 1], l: ['vol', 1000], tsp: ['vol', 5], tbsp: ['vol', 15],
  cup: ['vol', 240], floz: ['vol', 29.5735],
};

const ALIASES = {
  g: 'g', gr: 'g', gram: 'g', grams: 'g',
  kg: 'kg', kgs: 'kg', kilo: 'kg', kilos: 'kg', kilogram: 'kg', kilograms: 'kg',
  oz: 'oz', ounce: 'oz', ounces: 'oz',
  lb: 'lb', lbs: 'lb', pound: 'lb', pounds: 'lb',
  ml: 'ml', millilitre: 'ml', millilitres: 'ml', milliliter: 'ml', milliliters: 'ml',
  l: 'l', litre: 'l', litres: 'l', liter: 'l', liters: 'l',
  tsp: 'tsp', tspn: 'tsp', teaspoon: 'tsp', teaspoons: 'tsp',
  tbsp: 'tbsp', tbs: 'tbsp', tbls: 'tbsp', tblsp: 'tbsp', tablespoon: 'tbsp', tablespoons: 'tbsp',
  cup: 'cup', cups: 'cup',
};

const NUMBER = new RegExp(
  `^\\s*(?:(\\d+)\\s+(\\d+)/(\\d+)|(\\d+)/(\\d+)|(\\d+(?:\\.\\d+)?)\\s*([${V}])?|([${V}]))`,
);

/** @returns {{qty:number, unit:string|null, tail:string} | null} null when there is no leading number. */
export function parseMeasure(text) {
  if (!text) return null;
  const m = NUMBER.exec(text);
  if (!m) return null;

  let qty;
  if (m[1]) qty = Number(m[1]) + Number(m[2]) / Number(m[3]);
  else if (m[4]) qty = Number(m[4]) / Number(m[5]);
  else if (m[6]) qty = Number(m[6]) + (m[7] ? VULGAR[m[7]] : 0);
  else qty = VULGAR[m[8]];

  const rest = text.slice(m[0].length).trim();

  const word = /^([a-zA-Z]+)\b\.?\s*(.*)$/.exec(rest);
  if (word) {
    let key = word[1].toLowerCase();
    let tail = word[2];
    if (key === 'fl' && /^oz\b/i.test(tail)) {
      key = 'floz';
      tail = tail.replace(/^oz\b\.?\s*/i, '');
    }
    const unit = key === 'floz' ? 'floz' : ALIASES[key];
    // "200g/7oz": keep the first figure; we do our own conversions.
    if (unit) return { qty, unit, tail: tail.replace(/^\/\s*\d.*$/, '') };
  }
  return { qty, unit: null, tail: rest };
}

const FRACTIONS = [[0, ''], [1 / 8, '⅛'], [1 / 4, '¼'], [1 / 3, '⅓'], [1 / 2, '½'], [2 / 3, '⅔'], [3 / 4, '¾'], [1, '']];

/** 1.5 -> "1½", 0.33 -> "⅓", 12.4 -> "12" */
export function formatFraction(n) {
  if (n >= 10) return String(Math.round(n));
  let whole = Math.floor(n);
  const frac = n - whole;
  const [value, glyph] = FRACTIONS.reduce((best, f) => (Math.abs(f[0] - frac) < Math.abs(best[0] - frac) ? f : best));
  if (Math.abs(value - frac) > 0.06) return n < 1 ? n.toFixed(2).replace(/0$/, '') : n.toFixed(1).replace(/\.0$/, '');
  if (value === 1) whole += 1;
  if (whole === 0 && glyph === '') return '0';
  return `${whole || ''}${glyph}`;
}

function formatDecimal(n) {
  if (n >= 100) return String(Math.round(n / 5) * 5);
  if (n >= 10) return String(Math.round(n));
  return String(Math.round(n * 10) / 10);
}

const LABEL = { floz: 'fl oz' };
const label = (unit, qty) => (unit === 'cup' && qty > 1 ? 'cups' : LABEL[unit] ?? unit);

const NATIVE_METRIC = new Set(['g', 'kg', 'ml', 'l']);
const NATIVE_IMPERIAL = new Set(['oz', 'lb', 'floz', 'cup']);

/**
 * Scale a measure by `factor` and express it in the requested system.
 * Anything we cannot parse ("pinch", "Juice of 1 lemon") is returned untouched.
 */
export function convertMeasure(text, system = 'metric', factor = 1) {
  const parsed = parseMeasure(text);
  if (!parsed) return (text ?? '').trim();
  const { qty, unit, tail } = parsed;
  const scaled = qty * factor;

  if (!unit) return `${formatFraction(scaled)} ${tail}`.trim();

  const [kind, size] = UNITS[unit];
  const base = scaled * size;
  const keep = system === 'metric' ? NATIVE_METRIC.has(unit) : NATIVE_IMPERIAL.has(unit);
  const spoon = unit === 'tsp' || unit === 'tbsp';

  let out;
  if (spoon) {
    out = `${formatFraction(scaled)} ${unit}`;
  } else if (keep) {
    out = unit === 'cup' || unit === 'oz' || unit === 'lb' || unit === 'floz'
      ? `${unit === 'cup' ? formatFraction(scaled) : formatDecimal(scaled)} ${label(unit, scaled)}`
      : `${formatDecimal(scaled)} ${unit}`;
    // Re-normalise so 1500 g reads as 1.5 kg and 1200 ml as 1.2 l.
    if (system === 'metric') out = metricOf(kind, base);
  } else if (system === 'metric') {
    out = metricOf(kind, base);
  } else if (kind === 'mass') {
    out = base >= 453.592 ? `${formatDecimal(base / 453.592)} lb` : `${formatDecimal(base / 28.3495)} oz`;
  } else {
    out = base >= 240 ? `${formatFraction(base / 240)} ${label('cup', base / 240)}` : `${formatDecimal(base / 29.5735)} fl oz`;
  }
  return `${out} ${tail}`.trim();
}

function metricOf(kind, base) {
  if (kind === 'mass') return base >= 1000 ? `${formatDecimal(base / 1000)} kg` : `${formatDecimal(base)} g`;
  return base >= 1000 ? `${formatDecimal(base / 1000)} l` : `${formatDecimal(base)} ml`;
}
