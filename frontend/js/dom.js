// Small DOM helpers. `html` escapes every interpolated value unless it is wrapped in `raw()`,
// which is what keeps recipe text from ever being interpreted as markup.

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);

class Safe {
  constructor(value) {
    this.value = value;
  }
  toString() {
    return this.value;
  }
}

/** Mark a string as trusted markup. Only use on strings built by `html` or fixed literals. */
export const raw = (value) => new Safe(value);

function render(value) {
  if (value instanceof Safe) return value.value;
  if (Array.isArray(value)) return value.map(render).join('');
  if (value === null || value === undefined || value === false) return '';
  return esc(value);
}

export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((v, i) => {
    out += render(v) + strings[i + 1];
  });
  return new Safe(out);
}

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

/** Replace an element's children with trusted markup produced by `html`. */
export function mount(element, markup) {
  element.innerHTML = render(markup); // plain strings are escaped; only `html`/`raw` output is markup
}

export const icon = (name, extra = '') =>
  raw(`<svg class="icon ${esc(extra)}" aria-hidden="true" focusable="false"><use href="#i-${esc(name)}"/></svg>`);

export function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

export function toast(message, kind = 'info') {
  const host = $('#toasts');
  if (!host) return;
  const node = document.createElement('div');
  node.className = `toast toast-${kind}`;
  node.textContent = message; // textContent: never markup
  host.append(node);
  if (host.showPopover) { // re-open so the toasts sit above any modal dialog opened since
    if (host.matches(':popover-open')) host.hidePopover();
    host.showPopover();
  }
  setTimeout(() => node.classList.add('leaving'), 2600);
  setTimeout(() => {
    node.remove();
    if (!host.children.length && host.matches(':popover-open')) host.hidePopover();
  }, 3000);
}

/** Open a <dialog> if it is not already open. */
export function openDialog(dialog) {
  if (!dialog.open) dialog.showModal();
}

/** Match a pantry entry against an ingredient name on word boundaries ("egg" ≠ "eggplant"). */
export function pantryHas(pantry, ingredientName) {
  const name = ingredientName.toLowerCase();
  return pantry.some((item) => {
    const needle = item.toLowerCase().trim();
    if (!needle) return false;
    const escaped = needle.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return new RegExp(`\\b${escaped}(?:e?s)?\\b`).test(name);
  });
}

/**
 * A dish photo. It is requested through our own server first (no hotlink / referrer / mixed-content
 * surprises, cached by the browser); main.js retries the original address once if that fails, and the
 * coloured tile behind the <img> stays visible if neither works.
 */
export function photo(url, { size = 'medium', alt = '', eager = false } = {}) {
  if (!url) return '';
  const src = new URL('api/image', document.baseURI);
  src.searchParams.set('u', url);
  src.searchParams.set('size', size);
  return html`<img src="${src.href}" data-original="${url}" alt="${alt}" ${eager ? raw('fetchpriority="high"') : raw('loading="lazy"')} decoding="async" referrerpolicy="no-referrer">`;
}

/** Placeholder behind every photo: a coloured tile with the dish's initial. */
export const tile = (name, id) => {
  const initial = String(name ?? '?').trim().charAt(0).toUpperCase() || '?';
  return html`<span class="tile tone-${Number(String(id).replace(/\D/g, '') || 0) % 6}" aria-hidden="true">${initial}</span>`;
};
