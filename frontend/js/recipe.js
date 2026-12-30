// The recipe dialog: ingredients (scalable, unit-aware, pantry-aware), method with timers,
// favorites, sharing and meal-plan shortcuts.

import { api } from './api.js';
import { startCooking } from './cook.js';
import { $, html, icon, mount, pantryHas, photo, raw, tile, toast } from './dom.js';
import { convertMeasure } from './measure.js';
import { DAYS, MEALS, store } from './store.js';
import { stateHtml } from './views.js';
import { startTimer } from './timer.js';

const dlg = $('#recipe-dialog');
let current = null; // { recipe, scale, tab, checked }
let openToken = 0;

const safeUrl = (url) => (/^https?:\/\//i.test(url ?? '') ? url : null);
const SCALES = [0.5, 1, 2, 3];
const scaleLabel = (s) => (s === 0.5 ? '½×' : `${s}×`);

export async function showRecipe(id) {
  const token = ++openToken;
  if (!dlg.open) dlg.showModal();
  if (current?.recipe.id === String(id)) return render();

  mount(dlg, html`<div class="dlg-body">${stateHtml({ title: 'Loading recipe…', iconName: 'clock' })}</div>`);
  try {
    const recipe = await api.recipe(id);
    if (token !== openToken) return; // a newer open request won
    current = { recipe, scale: 1, tab: 'ingredients', checked: new Set() };
    render();
  } catch (error) {
    if (token !== openToken) return;
    current = null;
    mount(dlg, html`
      <div class="dlg-head"><h2>Recipe unavailable</h2><button class="btn btn-small" type="button" data-act="close">${icon('x')} Close</button></div>
      <div class="dlg-body">${stateHtml({ iconName: 'alert', title: 'We could not load this recipe', text: error.message })}</div>`);
  }
}

function render() {
  if (!current) return;
  const { recipe: r, scale, tab, checked } = current;
  const { units } = store.state.prefs;
  const { pantry } = store.state;
  const fav = store.isFavorite(r.id);
  const have = r.ingredients.filter((i) => pantryHas(pantry, i.name)).length;
  const video = safeUrl(r.youtube);
  const source = safeUrl(r.source);

  const scroller = $('.recipe-scroll', dlg);
  const scrollTop = scroller?.scrollTop ?? 0;
  const focused = document.activeElement?.dataset?.act;

  mount(dlg, html`
    <div class="recipe-hero">
      ${tile(r.name, r.id)}${photo(r.image, { size: 'large', eager: true })}
      <button class="btn close" type="button" data-act="close">${icon('x')} Close</button>
    </div>
    <div class="recipe-scroll">
      <div>
        <h2>${r.name}</h2>
        <div class="meta">
          ${r.area ? html`<span class="tag tag-accent">${r.area}</span>` : ''}
          ${r.category ? html`<span class="tag">${r.category}</span>` : ''}
          ${r.diet.vegan ? html`<span class="tag tag-good">Vegan</span>` : r.diet.vegetarian ? html`<span class="tag tag-good">Vegetarian</span>` : ''}
          ${r.tags.map((t) => html`<span class="tag">${t}</span>`)}
        </div>
      </div>

      <div class="toolbar">
        <button class="btn ${fav ? 'is-fav' : ''}" type="button" data-act="fav" aria-pressed="${String(fav)}">${icon('heart')} ${fav ? 'Saved' : 'Save'}</button>
        <button class="btn btn-accent" type="button" data-act="cook" ${r.steps.length ? '' : raw('disabled')}>${icon('play')} Start cooking</button>
        <button class="btn" type="button" data-act="share">${icon('share')} Share</button>
        ${video ? html`<a class="btn" href="${video}" target="_blank" rel="noopener noreferrer">${icon('link')} Video</a>` : ''}
        ${source ? html`<a class="btn" href="${source}" target="_blank" rel="noopener noreferrer">${icon('link')} Source</a>` : ''}
        <span class="plan-add">
          <select id="plan-day" aria-label="Day">${DAYS.map((d) => html`<option>${d}</option>`)}</select>
          <select id="plan-meal" aria-label="Meal">${MEALS.map((m) => html`<option ${m === 'dinner' ? raw('selected') : ''}>${m}</option>`)}</select>
          <button class="btn btn-small" type="button" data-act="plan">${icon('calendar')} Add to plan</button>
        </span>
      </div>

      <div class="tabs" role="tablist">
        <button type="button" role="tab" data-tab="ingredients" aria-selected="${String(tab === 'ingredients')}">Ingredients (${r.ingredients.length})</button>
        <button type="button" role="tab" data-tab="method" aria-selected="${String(tab === 'method')}">Method (${r.steps.length})</button>
      </div>

      ${tab === 'ingredients'
        ? html`
          <div class="toolbar">
            <span class="scale" role="group" aria-label="Scale ingredients">Scale
              ${SCALES.map((s) => html`<button type="button" data-scale="${s}" aria-pressed="${String(s === scale)}">${scaleLabel(s)}</button>`)}
            </span>
            ${pantry.length ? html`<span class="side-note">${have} of ${r.ingredients.length} in your pantry</span>` : ''}
          </div>
          <ul class="ing-list">
            ${r.ingredients.map((ing, i) => html`
              <li class="ing ${pantryHas(pantry, ing.name) ? 'have' : ''}">
                <input type="checkbox" id="ing-${i}" data-ing="${i}" ${checked.has(i) ? raw('checked') : ''}>
                <label for="ing-${i}"><span>${ing.name}</span><span class="amount">${convertMeasure(ing.measure, units, scale)}</span></label>
              </li>`)}
          </ul>
          <div class="toolbar">
            <button class="btn" type="button" data-act="add-all">${icon('cart')} Add all to list</button>
            ${pantry.length && have < r.ingredients.length ? html`<button class="btn" type="button" data-act="add-missing">${icon('plus')} Add what I'm missing</button>` : ''}
          </div>`
        : r.steps.length
          ? html`<ol class="steps">${r.steps.map((s, i) => html`
              <li><div><p>${s.text}</p>
                ${s.minutes ? html`<button class="btn btn-small" type="button" data-act="timer" data-min="${s.minutes}" data-step="${i + 1}">${icon('clock')} ${s.minutes} min timer</button>` : ''}
              </div></li>`)}</ol>`
          : html`<p class="empty-note">No instructions were provided for this recipe.</p>`}
    </div>`);

  const nextScroller = $('.recipe-scroll', dlg);
  if (nextScroller) nextScroller.scrollTop = scrollTop;
  if (focused) $(`[data-act="${focused}"]`, dlg)?.focus();
}

async function share() {
  const url = `${location.origin}${location.pathname}#/recipe/${current.recipe.id}`;
  const data = { title: current.recipe.name, text: `${current.recipe.name} on Ezyrexipe`, url };
  try {
    if (navigator.share) return await navigator.share(data);
    await navigator.clipboard.writeText(url);
    toast('Link copied', 'success');
  } catch (error) {
    if (error?.name !== 'AbortError') toast('Could not share this recipe', 'error');
  }
}

dlg.addEventListener('click', (e) => {
  if (e.target === dlg) return dlg.close();
  if (!current) return e.target.closest('[data-act="close"]') && dlg.close();

  const scaleBtn = e.target.closest('[data-scale]');
  if (scaleBtn) {
    current.scale = Number(scaleBtn.dataset.scale);
    return render();
  }
  const tabBtn = e.target.closest('[data-tab]');
  if (tabBtn) {
    current.tab = tabBtn.dataset.tab;
    return render();
  }

  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const { recipe } = current;
  switch (btn.dataset.act) {
    case 'close':
      dlg.close();
      break;
    case 'fav':
      toast(store.toggleFavorite(recipe.id) ? 'Saved to favorites' : 'Removed from favorites', 'success');
      break;
    case 'cook':
      startCooking(recipe);
      break;
    case 'share':
      share();
      break;
    case 'timer':
      startTimer(Number(btn.dataset.min), `Step ${btn.dataset.step} · ${recipe.name}`);
      break;
    case 'add-all':
    case 'add-missing': {
      const wanted = btn.dataset.act === 'add-all'
        ? recipe.ingredients
        : recipe.ingredients.filter((i) => !pantryHas(store.state.pantry, i.name));
      const added = store.addToList(wanted);
      toast(added ? `Added ${added} item${added > 1 ? 's' : ''} to your shopping list` : 'Already on your list', added ? 'success' : 'info');
      break;
    }
    case 'plan': {
      const day = $('#plan-day', dlg).value;
      const meal = $('#plan-meal', dlg).value;
      store.setPlan(day, meal, recipe);
      toast(`Planned for ${day} ${meal}`, 'success');
      break;
    }
  }
});

dlg.addEventListener('change', (e) => {
  const box = e.target.closest('[data-ing]');
  if (!box || !current) return;
  const i = Number(box.dataset.ing);
  if (box.checked) current.checked.add(i);
  else current.checked.delete(i);
});

// Re-render when favorites, pantry or units change while the dialog is open.
store.onChange(() => {
  if (dlg.open && current) render();
});

dlg.addEventListener('close', () => {
  openToken += 1; // cancel any in-flight load
});
