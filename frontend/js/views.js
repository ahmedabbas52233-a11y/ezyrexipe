// Markup builders: recipe cards, cuisine tiles, filters, and loading / empty / error states.

import { html, icon, photo, tile } from './dom.js';
import { store } from './store.js';

const tag = (text, cls = '') => html`<span class="tag ${cls}">${text}</span>`;

export function cardHtml(item, index = 99) {
  const fav = store.isFavorite(item.id);
  const tags = [];
  if (item.pantryHits) tags.push(tag(`Uses ${item.pantryHits} of ${item.pantrySize} of your ingredients`, 'tag-good'));
  if (item.area) tags.push(tag(item.area));
  if (item.category) tags.push(tag(item.category));
  if (item.diet?.vegan) tags.push(tag('Vegan', 'tag-good'));
  else if (item.diet?.vegetarian) tags.push(tag('Vegetarian', 'tag-good'));

  return html`<li class="card">
    <button class="card-main" type="button" data-open="${item.id}">
      <span class="thumb">${tile(item.name, item.id)}${photo(item.image, { size: 'small', eager: index < 4 })}</span>
      <span class="card-body">
        <span class="card-title">${item.name}</span>
        ${tags.length ? html`<span class="meta">${tags}</span>` : ''}
      </span>
    </button>
    <button class="fav ${fav ? 'is-fav' : ''}" type="button" data-fav="${item.id}" aria-pressed="${String(fav)}"
      aria-label="Save ${item.name} to favorites">${icon('heart')} <span data-fav-text>${fav ? 'Saved' : 'Save'}</span></button>
  </li>`;
}

export const gridHtml = (items) => html`<ul class="grid">${items.map((item, i) => cardHtml(item, i))}</ul>`;

export const skeletonHtml = (n = 8) =>
  html`<ul class="grid" aria-busy="true" aria-label="Loading recipes">${Array.from({ length: n }, () => html`<li class="skeleton"></li>`)}</ul>`;

/** Cuisines as compact chips: flag + cuisine name (the country is searchable and read by screen readers). */
export const cuisinesHtml = (areas, current = '') =>
  html`<ul class="chips cuisine-chips">${areas.map((a) => html`<li><a class="chip cuisine" href="#/area/${encodeURIComponent(a.name)}" ${a.name === current ? 'aria-current="page"' : ''}>
      <span class="flag" aria-hidden="true">${a.flag}</span>${a.label}${a.country ? html`<span class="sr-only"> cuisine, from ${a.country}</span>` : ''}
    </a></li>`)}</ul>`;

export const categoriesHtml = (categories, current = '') =>
  html`<ul class="chips">${categories.map((c) => html`<li><a class="chip" href="#/category/${encodeURIComponent(c)}" ${c === current ? 'aria-current="page"' : ''}>${c}</a></li>`)}</ul>`;

export const filterBarHtml = (diet) => html`<div class="filters" role="group" aria-labelledby="filters-label">
  <span class="filters-label" id="filters-label">Show:</span>
  <span class="segmented">${[['any', 'All dishes'], ['vegetarian', 'Vegetarian'], ['vegan', 'Vegan']].map(
    ([id, label]) => html`<button type="button" data-diet="${id}" aria-pressed="${String(diet === id)}">${label}</button>`)}</span>
  <small>Vegetarian and vegan are worked out from ingredient names, so check labels if it matters.</small>
</div>`;

export function stateHtml({ iconName = 'bowl', title, text = '', actions = [] }) {
  return html`<div class="state">
    ${icon(iconName)}
    <h2>${title}</h2>
    ${text ? html`<p>${text}</p>` : ''}
    ${actions.length ? html`<div class="toolbar">${actions.map((a) => html`<button class="btn ${a.accent ? 'btn-accent' : ''}" type="button" data-view-action="${a.id}">${a.label}</button>`)}</div>` : ''}
  </div>`;
}

export function headHtml(title, subtitle = '', back = '') {
  return html`<div class="view-head">${back ? html`<a class="crumb" href="${back}">← All cuisines</a>` : ''}<h1 tabindex="-1">${title}</h1>${subtitle ? html`<p>${subtitle}</p>` : ''}</div>`;
}

export const moreHtml = (shown, total) => html`<div class="more">
  <p id="more-note">Showing ${shown} of ${total} dishes</p>
  <button class="btn btn-big" type="button" data-view-action="more">Show more dishes</button>
</div>`;
