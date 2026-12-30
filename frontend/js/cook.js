// Full-screen, one-step-at-a-time cooking mode.

import { $, html, icon, mount, toast } from './dom.js';
import { startTimer } from './timer.js';

const dlg = $('#cook-dialog');
let recipe = null;
let index = 0;
let wakeLock = null;

async function keepAwake() {
  try {
    wakeLock = await navigator.wakeLock?.request('screen');
  } catch {
    wakeLock = null; // unsupported or denied: not essential
  }
}

function render() {
  const step = recipe.steps[index];
  const last = index === recipe.steps.length - 1;
  mount(dlg, html`
    <div class="dlg-head">
      <h2>${recipe.name}</h2>
      <button class="btn btn-small" type="button" data-act="close">${icon('x')} Exit cooking</button>
    </div>
    <div class="cook-body">
      <div class="cook-step-label">Step ${index + 1} of ${recipe.steps.length}</div>
      <p class="cook-text">${step.text}</p>
      ${step.minutes ? html`<div class="toolbar"><button class="btn" type="button" data-act="timer">${icon('clock')} Start ${step.minutes} min timer</button></div>` : ''}
      <div class="cook-progress" role="progressbar" aria-valuemin="1" aria-valuemax="${recipe.steps.length}" aria-valuenow="${index + 1}"><span></span></div>
    </div>
    <div class="dlg-foot">
      <button class="btn" type="button" data-act="prev" ${index === 0 ? 'disabled' : ''}>${icon('left')} Back</button>
      <button class="btn btn-accent" type="button" data-act="next">${last ? 'Finish' : 'Next'} ${icon(last ? 'check' : 'right')}</button>
    </div>`);
  $('.cook-progress', dlg).style.setProperty('--p', String(((index + 1) / recipe.steps.length) * 100));
  $('[data-act="next"]', dlg).focus();
}

export function startCooking(r) {
  if (!r.steps.length) return;
  recipe = r;
  index = 0;
  render();
  if (!dlg.open) dlg.showModal();
  keepAwake();
}

function go(delta) {
  const next = index + delta;
  if (next < 0) return;
  if (next >= recipe.steps.length) {
    dlg.close();
    toast('Enjoy your meal!', 'success');
    return;
  }
  index = next;
  render();
}

dlg.addEventListener('click', (e) => {
  if (e.target === dlg) return dlg.close();
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act === 'close') dlg.close();
  if (act === 'prev') go(-1);
  if (act === 'next') go(1);
  if (act === 'timer') startTimer(recipe.steps[index].minutes, `Step ${index + 1} · ${recipe.name}`);
});

dlg.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowRight') go(1);
  if (e.key === 'ArrowLeft') go(-1);
});

dlg.addEventListener('close', () => {
  wakeLock?.release?.().catch(() => {});
  wakeLock = null;
});
