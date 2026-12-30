// Pantry, shopping list and weekly planner dialogs.

import { api } from './api.js';
import { $, html, icon, mount, toast } from './dom.js';
import { DAYS, MEALS, store } from './store.js';

const AISLES = ['Produce', 'Meat & Seafood', 'Dairy & Eggs', 'Pantry', 'Spices', 'Other'];

const head = (title) => html`<div class="dlg-head"><h2>${title}</h2>
  <button class="btn btn-small" type="button" data-act="close">${icon('x')} Close</button></div>`;

/** Shared plumbing: backdrop click, [data-act=close], and re-render while open on state changes. */
function panel(dialog, render, onClick) {
  dialog.addEventListener('click', (e) => {
    if (e.target === dialog) return dialog.close();
    if (e.target.closest('[data-act="close"]')) return dialog.close();
    onClick?.(e);
  });
  store.onChange(() => {
    if (dialog.open) render();
  });
  return () => {
    render();
    if (!dialog.open) dialog.showModal();
  };
}

// ------------------------------------------------------------------ pantry

const pantryDlg = $('#pantry-dialog');

function renderPantry() {
  const { pantry } = store.state;
  const typing = document.activeElement?.name === 'item';
  mount(pantryDlg, html`
    ${head('Your pantry')}
    <div class="dlg-body">
      <p>Add what you already have. We will find dishes that use it.</p>
      <form class="add-row" data-form="pantry">
        <input name="item" placeholder="e.g. chicken, rice, garlic" maxlength="120" autocomplete="off" aria-label="Add pantry items, separated by commas">
        <button class="btn btn-accent" type="submit">Add</button>
      </form>
      ${pantry.length
        ? html`<ul class="pill-list">${pantry.map((p) => html`<li class="pill">${p}<button type="button" data-remove="${p}" aria-label="Remove ${p}">${icon('x')}</button></li>`)}</ul>`
        : html`<p class="empty-note">Nothing here yet.</p>`}
    </div>
    <div class="dlg-foot">
      <button class="btn btn-ghost btn-danger" type="button" data-act="clear" ${pantry.length ? '' : 'disabled'}>Clear all</button>
      <button class="btn btn-accent" type="button" data-act="find" ${pantry.length ? '' : 'disabled'}>Find recipes</button>
    </div>`);
  if (typing) $('input[name="item"]', pantryDlg).focus();
}

export const openPantry = panel(pantryDlg, renderPantry, (e) => {
  const remove = e.target.closest('[data-remove]');
  if (remove) return store.removePantry(remove.dataset.remove);
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act === 'clear') store.clearPantry();
  if (act === 'find') {
    pantryDlg.close();
    location.hash = '#/pantry-recipes';
  }
});

pantryDlg.addEventListener('submit', (e) => {
  e.preventDefault();
  const input = e.target.querySelector('input[name="item"]');
  if (!input) return;
  const added = input.value.split(',').map((v) => store.addPantry(v)).filter(Boolean).length;
  if (!added && input.value.trim()) toast('Already in your pantry', 'info');
  input.value = '';
  $('input[name="item"]', pantryDlg)?.focus();
});

// ------------------------------------------------------------------ shopping list

const listDlg = $('#list-dialog');

function renderList() {
  const items = store.state.list.map((item, i) => ({ ...item, i }));
  const groups = AISLES.map((aisle) => [aisle, items.filter((it) => (AISLES.includes(it.aisle) ? it.aisle : 'Other') === aisle)])
    .filter(([, group]) => group.length);

  mount(listDlg, html`
    ${head('Shopping list')}
    <div class="dlg-body">
      ${items.length
        ? groups.map(([aisle, group]) => html`
            <section class="aisle"><h3>${aisle}</h3>
              ${group.map((it) => html`
                <div class="list-item">
                  <input type="checkbox" id="li-${it.i}" data-check="${it.i}" ${it.checked ? 'checked' : ''}>
                  <label for="li-${it.i}">${it.measure ? html`<span class="amount">${it.measure}</span>` : ''}${it.name}</label>
                  <button class="btn btn-small" type="button" data-remove="${it.i}">${icon('trash')} Remove<span class="sr-only"> ${it.name}</span></button>
                </div>`)}
            </section>`)
        : html`<p class="empty-note">Your list is empty. Open a recipe and choose “Add all to list”.</p>`}
    </div>
    <div class="dlg-foot">
      <span>
        <button class="btn btn-small" type="button" data-act="clear-checked" ${items.some((i) => i.checked) ? '' : 'disabled'}>Remove ticked</button>
        <button class="btn btn-small btn-ghost btn-danger" type="button" data-act="clear" ${items.length ? '' : 'disabled'}>Clear all</button>
      </span>
      <button class="btn btn-accent" type="button" data-act="print" ${items.length ? '' : 'disabled'}>${icon('printer')} Print</button>
    </div>`);
}

export const openList = panel(listDlg, renderList, (e) => {
  const remove = e.target.closest('[data-remove]');
  if (remove) return store.removeListItem(Number(remove.dataset.remove));
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act === 'clear') store.clearList();
  if (act === 'clear-checked') store.clearChecked();
  if (act === 'print') {
    document.body.classList.add('printing-list');
    window.addEventListener('afterprint', () => document.body.classList.remove('printing-list'), { once: true });
    window.print();
  }
});

listDlg.addEventListener('change', (e) => {
  const box = e.target.closest('[data-check]');
  if (box) store.toggleListItem(Number(box.dataset.check));
});

// ------------------------------------------------------------------ planner

const plannerDlg = $('#planner-dialog');
let plannerRun = 0;

async function renderPlanner() {
  const run = ++plannerRun;
  let favorites = [];
  try {
    favorites = await api.many(store.state.favorites);
  } catch {
    /* planner still works for already-planned meals */
  }
  if (run !== plannerRun) return;

  const { plan } = store.state;
  const slot = (day, meal) => {
    const key = `${day}-${meal}`;
    const entry = plan[key];
    return entry
      ? html`<div class="slot filled"><button class="open" type="button" data-open="${entry.id}">${entry.name}</button>
          <button class="clear" type="button" data-clear="${key}">remove</button></div>`
      : html`<div class="slot"><select data-slot="${key}" aria-label="Add a recipe for ${day} ${meal}">
          <option value="">+ Add</option>
          ${favorites.map((f) => html`<option value="${f.id}">${f.name}</option>`)}
          <option value="__random">Surprise me</option></select></div>`;
  };

  mount(plannerDlg, html`
    ${head('Meal planner')}
    <div class="dlg-body">
      <div class="week">
        <div class="corner"></div>${DAYS.map((d) => html`<div class="day">${d}</div>`)}
        ${MEALS.map((meal) => html`<div class="meal">${meal}</div>${DAYS.map((day) => slot(day, meal))}`)}
      </div>
      <p class="side-note">Pick from your favorites, or open any recipe and use “Add to plan”.</p>
    </div>
    <div class="dlg-foot">
      <button class="btn btn-ghost btn-danger" type="button" data-act="clear" ${Object.keys(plan).length ? '' : 'disabled'}>Clear plan</button>
      <button class="btn btn-accent" type="button" data-act="shop" ${Object.keys(plan).length ? '' : 'disabled'}>${icon('cart')} Add week's ingredients to list</button>
    </div>`);
}

export const openPlanner = panel(plannerDlg, renderPlanner, async (e) => {
  const open = e.target.closest('[data-open]');
  if (open) {
    location.hash = `#/recipe/${open.dataset.open}`;
    return;
  }
  const clear = e.target.closest('[data-clear]');
  if (clear) {
    const [day, meal] = clear.dataset.clear.split('-');
    return store.clearPlan(day, meal);
  }
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act === 'clear') store.clearWholePlan();
  if (act === 'shop') {
    try {
      const ids = [...new Set(Object.values(store.state.plan).map((p) => p.id))];
      const recipes = await api.many(ids);
      const added = store.addToList(recipes.flatMap((r) => r.ingredients));
      toast(added ? `Added ${added} items to your shopping list` : 'Everything is already on your list', 'success');
    } catch (error) {
      toast(error.message, 'error');
    }
  }
});

plannerDlg.addEventListener('change', async (e) => {
  const select = e.target.closest('[data-slot]');
  if (!select || !select.value) return;
  const [day, meal] = select.dataset.slot.split('-');
  try {
    const recipe = select.value === '__random' ? await api.random() : await api.recipe(select.value);
    store.setPlan(day, meal, recipe);
  } catch (error) {
    toast(error.message, 'error');
    select.value = '';
  }
});


// ------------------------------------------------------------------ display settings

const settingsDlg = $('#settings-dialog');

const CHOICES = {
  textSize: [['standard', 'Standard'], ['large', 'Large'], ['xlarge', 'Extra large']],
  theme: [['dark', 'Dark'], ['light', 'Light'], ['contrast', 'High contrast']],
  units: [['metric', 'Metric (g, ml)'], ['imperial', 'US (oz, cups)']],
};

function renderSettings() {
  const { prefs } = store.state;
  const group = (key, legend) => html`<fieldset>
    <legend>${legend}</legend>
    <div class="segmented" role="group" aria-label="${legend}">${CHOICES[key].map(
      ([value, label]) => html`<button type="button" data-pref="${key}" data-value="${value}" aria-pressed="${String(prefs[key] === value)}">${label}</button>`)}</div>
  </fieldset>`;
  mount(settingsDlg, html`
    ${head('Display and units')}
    <div class="dlg-body">
      ${group('textSize', 'Text size')}
      ${group('theme', 'Colors')}
      ${group('units', 'Measurements')}
      <p class="section-note">Your choices are saved on this device.</p>
    </div>`);
}

export const openSettings = panel(settingsDlg, renderSettings, (e) => {
  const button = e.target.closest('[data-pref]');
  if (button) store.setPref(button.dataset.pref, button.dataset.value);
});
