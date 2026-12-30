// App shell: hash router, sidebar, header controls and the browse / search / pantry views.

import { api } from './api.js';
import { $, $$, debounce, html, icon, mount, toast } from './dom.js';
import { openList, openPantry, openPlanner, openSettings } from './panels.js';
import { showRecipe } from './recipe.js';
import { store } from './store.js';
import { categoriesHtml, cuisinesHtml, filterBarHtml, gridHtml, headHtml, moreHtml, skeletonHtml, stateHtml } from './views.js';

const view = $('#view');
const DIALOG_ROUTES = new Set(['recipe', 'pantry', 'list', 'planner', 'settings']);
const filters = { diet: 'any' };

let token = 0; // invalidates in-flight view loads when the user navigates again
let lastViewHash = '#/';
let hasView = false;
let firstPaint = true;
let currentPage = null;
const PAGE_SIZE = 24;

// ---------------------------------------------------------------- routing

function parseHash() {
  const [name = '', ...rest] = location.hash.replace(/^#\/?/, '').split('/');
  try {
    return { name, param: decodeURIComponent(rest.join('/')) };
  } catch {
    return { name: '', param: '' }; // malformed %-escape: fall back to home
  }
}

const go = (hash) => {
  location.hash = hash;
};

async function route() {
  const { name, param } = parseHash();
  if (DIALOG_ROUTES.has(name)) {
    if (!hasView) loadView('', ''); // a deep link still gets a page behind the dialog
    if (name === 'recipe' && param) showRecipe(param);
    if (name === 'pantry') openPantry();
    if (name === 'list') openList();
    if (name === 'planner') openPlanner();
    if (name === 'settings') openSettings();
    return;
  }

  lastViewHash = location.hash || '#/';
  $$('dialog[open]').forEach((d) => d.close());
  await loadView(name, param);
}

// Closing the last dialog puts the address bar back on the page underneath.
function onDialogClosed() {
  if ($$('dialog[open]').length) return;
  if (DIALOG_ROUTES.has(parseHash().name)) history.replaceState(null, '', lastViewHash);
}

// ---------------------------------------------------------------- views

async function loadView(name, param) {
  const mine = ++token;
  hasView = true;
  markNav(name);
  if (name !== 'search') $('#search-input').value = '';
  mount(view, skeletonHtml());

  try {
    const page = await buildPage(name, param);
    if (mine !== token) return;
    await show(page, mine);
  } catch (error) {
    if (mine !== token) return;
    mount(view, stateHtml({
      iconName: 'alert',
      title: 'Something went wrong',
      text: error.message,
      actions: [{ id: 'retry', label: 'Try again', accent: true }],
    }));
  }
  if (mine === token) window.scrollTo(0, 0);
}

/** Decide what to fetch for a route. Returns { title, subtitle, items, lead, empty }. */
async function buildPage(name, param) {
  switch (name) {
    case 'area': {
      const areas = await api.areas();
      const area = areas.find((a) => a.name === param);
      const items = await api.browse({ area: param });
      return {
        title: `${area?.flag ?? '🍽️'} ${area?.label ?? param} cuisine`,
        subtitle: `${area?.country ? `Dishes from ${area.country} · ` : ''}${items.length} dish${items.length === 1 ? '' : 'es'}`,
        back: '#/cuisines',
        items,
        empty: { title: 'No dishes here yet', text: 'Try another cuisine.' },
      };
    }
    case 'category': {
      const items = await api.browse({ category: param });
      return { title: param, subtitle: `${items.length} recipes`, back: '#/cuisines', items, empty: { title: 'Nothing in this category' } };
    }
    case 'search': {
      if (param.trim().length < 2) return buildPage('', '');
      const items = await api.search(param);
      return {
        title: `Results for “${param}”`,
        subtitle: `${items.length} recipe${items.length === 1 ? '' : 's'}`,
        items,
        empty: { title: 'No recipes found', text: 'Check the spelling, or search by a main ingredient such as “chicken”.' },
      };
    }
    case 'favorites': {
      const items = await api.many(store.state.favorites);
      return {
        title: 'Your favorites',
        subtitle: items.length ? `${items.length} saved` : '',
        items,
        empty: { iconName: 'heart', title: 'No favorites yet', text: 'Tap the heart on any recipe to keep it here.' },
      };
    }
    case 'pantry-recipes':
      return pantryPage();
    case 'cuisines': {
      const [areas, categories] = await Promise.all([api.areas(), api.categories()]);
      return { browse: { areas, categories }, title: 'Choose a cuisine or category', items: [] };
    }
    default: {
      const { items, total } = await api.dishes(0, PAGE_SIZE);
      return {
        lead: html`<section class="hero">
            <h1>What are we cooking today?</h1>
            <div class="row">
              <button class="btn btn-accent" type="button" data-view-action="random">${icon('shuffle')} Surprise me</button>
              <button class="btn" type="button" data-view-action="pantry">${icon('bag')} Cook with my pantry</button>
            </div></section>`,
        title: 'Dishes from around the world',
        note: 'A mix of cuisines and categories. Use “All cuisines” above to browse by country.',
        items,
        total,
        offset: items.length, // how far into the catalogue we have read (items may be fewer if repeats were dropped)
        empty: { title: 'No dishes match this filter', text: 'Choose “All dishes” to see everything.' },
        isHome: true,
      };
    }
  }
}

async function pantryPage() {
  const { pantry } = store.state;
  if (!pantry.length) {
    return {
      title: 'Cook with what you have',
      items: [],
      empty: {
        iconName: 'bag',
        title: 'Your pantry is empty',
        text: 'Add a few ingredients and we will find dishes that use them.',
        actions: [{ id: 'pantry', label: 'Open pantry', accent: true }],
      },
    };
  }
  // TheMealDB can only filter by one ingredient at a time, so ask once per pantry item and rank by overlap.
  const settled = await Promise.allSettled(pantry.map((p) => api.browse({ ingredient: p })));
  if (settled.every((s) => s.status === 'rejected')) throw settled[0].reason;

  const tally = new Map();
  settled.forEach((result) => {
    if (result.status !== 'fulfilled') return;
    result.value.forEach((item) => {
      const entry = tally.get(item.id) ?? { ...item, pantryHits: 0, pantrySize: pantry.length };
      entry.pantryHits += 1;
      tally.set(item.id, entry);
    });
  });
  const items = [...tally.values()].sort((a, b) => b.pantryHits - a.pantryHits || a.name.localeCompare(b.name)).slice(0, 60);
  return {
    title: 'Cook with what you have',
    subtitle: `Ranked by how many of your ${pantry.length} pantry items each dish uses`,
    items,
    empty: {
      iconName: 'bag',
      title: 'No matches yet',
      text: 'Try simpler ingredient names, like “chicken” or “rice”.',
      actions: [{ id: 'pantry', label: 'Edit pantry', accent: true }],
    },
  };
}

async function show(page, mine) {
  if (page.browse) {
    const { areas, categories } = page.browse;
    mount(view, html`
      ${headHtml(page.title, 'Every cuisine and category in one place.')}
      <section class="section" aria-labelledby="cu-title"><h2 class="section-title" id="cu-title">Cuisines (${areas.length})</h2>${cuisinesHtml(areas)}</section>
      <section class="section" aria-labelledby="ca-title"><h2 class="section-title" id="ca-title">Categories (${categories.length})</h2>${categoriesHtml(categories)}</section>`);
    return afterShow(page.title);
  }

  currentPage = page;
  let shown = page.items;
  let note = page.subtitle ?? '';

  if (filters.diet !== 'any' && page.items.length) {
    const full = await api.many(page.items.map((i) => i.id));
    if (mine !== token) return;
    const extras = new Map(page.items.map((i) => [i.id, i]));
    shown = full
      .filter((r) => (filters.diet === 'vegan' ? r.diet.vegan : r.diet.vegetarian))
      .map((r) => ({ ...extras.get(r.id), ...r }));
    note = `${shown.length} of ${page.items.length} are ${filters.diet}`;
  }

  mount(view, html`
    ${page.lead ?? ''}
    ${page.isHome ? html`<h2 class="section-title" id="picks-title">${page.title}</h2><p class="section-note">${page.note}</p>` : headHtml(page.title, note, page.back)}
    ${page.items.length || filters.diet !== 'any' ? filterBarHtml(filters.diet) : ''}
    ${shown.length ? gridHtml(shown) : stateHtml(page.empty ?? { title: 'Nothing to show' })}
    ${page.total > (page.offset ?? page.items.length) ? moreHtml(page.items.length, page.total) : ''}`);
  afterShow(page.isHome ? '' : page.title, shown.length);
}

/** Tell screen-reader users what appeared and move them to it; sighted keyboard users keep their place. */
function afterShow(title, count) {
  const clean = title.replace(/^\p{Extended_Pictographic}[\p{Extended_Pictographic}\p{Regional_Indicator}\uFE0F\u200D]*\s*/u, '');
  $('#status').textContent = title ? `${clean}${count === undefined ? '' : `, ${count} recipes`}` : 'Home page';
  document.title = clean ? `${clean} – Ezyrexipe` : 'Ezyrexipe – find something to cook';
  if (!firstPaint) $('h1', view)?.focus({ preventScroll: true });
  firstPaint = false;
}

function markNav(name) {
  $$('.nav-link').forEach((link) => {
    if (link.dataset.nav === name) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
}

// ---------------------------------------------------------------- view interactions

view.addEventListener('click', async (e) => {
  const open = e.target.closest('[data-open]');
  if (open) return go(`#/recipe/${open.dataset.open}`);

  const fav = e.target.closest('[data-fav]');
  if (fav) {
    const now = store.toggleFavorite(fav.dataset.fav);
    toast(now ? 'Saved to favorites' : 'Removed from favorites', 'success');
    if (!now && parseHash().name === 'favorites') {
      fav.closest('.card')?.remove();
      if (!$('.card', view)) loadView('favorites', '');
    }
    return;
  }

  const diet = e.target.closest('[data-diet]');
  if (diet) {
    filters.diet = diet.dataset.diet;
    const { name, param } = parseHash();
    return loadView(DIALOG_ROUTES.has(name) ? '' : name, param);
  }

  const action = e.target.closest('[data-view-action]')?.dataset.viewAction;

  if (action === 'more' && currentPage) {
    const button = e.target.closest('[data-view-action]');
    button.disabled = true;
    button.textContent = 'Loading…';
    try {
      const next = await api.dishes(currentPage.offset, PAGE_SIZE);
      // The server reshuffles its catalogue now and then; never show the same dish twice.
      const known = new Set(currentPage.items.map((i) => i.id));
      const fresh = next.items.filter((i) => !known.has(i.id));
      currentPage.items.push(...fresh);
      currentPage.offset += next.items.length;
      currentPage.total = next.total;
      await show(currentPage, token);
      // Keyboard and screen-reader users land on the first new dish (it may be hidden by a diet filter).
      const added = new Set(fresh.map((i) => i.id));
      $$('.card-main', view).find((b) => added.has(b.dataset.open))?.focus();
      $('#status').textContent = `${fresh.length} more dishes loaded`;
    } catch (error) {
      button.disabled = false;
      button.textContent = 'Show more dishes';
      toast(error.message, 'error');
    }
    return;
  }
  if (action === 'retry') {
    const { name, param } = parseHash();
    loadView(DIALOG_ROUTES.has(name) ? '' : name, param);
  }
  if (action === 'random') $('#random-btn').click();
  if (action === 'pantry') openPantry();
});

// ---------------------------------------------------------------- header

const randomBtn = $('#random-btn');
randomBtn.addEventListener('click', async () => {
  randomBtn.disabled = true;
  try {
    const recipe = await api.random();
    go(`#/recipe/${recipe.id}`);
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    randomBtn.disabled = false;
  }
});

const searchInput = $('#search-input');
function runSearch() {
  const q = searchInput.value.trim();
  if (q.length >= 2) {
    const hash = `#/search/${encodeURIComponent(q)}`;
    // While typing, replace the history entry instead of adding one per pause, so Back leaves the search.
    if (parseHash().name === 'search') location.replace(hash);
    else go(hash);
  } else if (!q && parseHash().name === 'search') {
    location.replace('#/');
  }
}
searchInput.addEventListener('input', debounce(runSearch, 400));
$('#search-form').addEventListener('submit', (e) => {
  e.preventDefault();
  runSearch();
});

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Recognition) {
  const voice = $('#voice-btn');
  voice.hidden = false;
  voice.addEventListener('click', () => {
    const rec = new Recognition();
    rec.interimResults = false;
    rec.onstart = () => voice.classList.add('listening');
    rec.onend = () => voice.classList.remove('listening');
    rec.onerror = () => toast('Voice search failed', 'error');
    rec.onresult = (event) => {
      searchInput.value = event.results[0][0].transcript;
      runSearch();
    };
    rec.start();
  });
}

function syncChrome() {
  const { favorites, pantry, list, prefs } = store.state;
  [['#fav-count', favorites.length], ['#pantry-count', pantry.length], ['#list-count', list.filter((i) => !i.checked).length]].forEach(([sel, n]) => {
    const badge = $(sel);
    badge.textContent = n;
    badge.hidden = n === 0;
  });
  document.documentElement.setAttribute('data-theme', prefs.theme);
  document.documentElement.setAttribute('data-text', prefs.textSize);
  $('meta[name="theme-color"]')?.setAttribute('content', { light: '#fbf8f4', contrast: '#000000' }[prefs.theme] ?? '#101018');

  // Keep heart buttons in the grid in sync without re-rendering (and re-animating) every card.
  $$('[data-fav]', view).forEach((b) => {
    const on = store.isFavorite(b.dataset.fav);
    b.classList.toggle('is-fav', on);
    b.setAttribute('aria-pressed', String(on));
    const label = $('[data-fav-text]', b);
    if (label) label.textContent = on ? 'Saved' : 'Save';
  });
}
store.onChange(syncChrome);

// A photo that fails to load is retried once from its original address; if that fails too, the
// coloured tile behind it stays visible.
document.addEventListener('error', (e) => {
  const img = e.target;
  if (!(img instanceof HTMLImageElement)) return;
  const original = img.dataset.original;
  if (original?.startsWith('https://') && !img.dataset.retried) {
    img.dataset.retried = '1';
    img.src = original;
  } else {
    img.classList.add('img-failed');
  }
}, true);

window.addEventListener('offline', () => toast('You are offline. Saved recipes still work.', 'info'));
window.addEventListener('online', () => toast('Back online', 'success'));

// ---------------------------------------------------------------- boot

$$('dialog').forEach((d) => d.addEventListener('close', onDialogClosed));
window.addEventListener('hashchange', route);
syncChrome();
route();

if ('serviceWorker' in navigator && (location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(location.hostname))) {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}
