// One kitchen timer, shown as a floating chip. Uses wall-clock time, so it stays
// accurate even when the browser throttles background tabs.

import { $, html, icon, mount, toast } from './dom.js';

const el = $('#timer');
let label = '';
let end = 0;
let remaining = 0;
let paused = false;
let ticker = null;

const clock = (ms) => {
  const total = Math.max(0, Math.ceil(ms / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
};

function draw(done = false) {
  mount(el, done
    ? html`<div><strong>Time's up</strong><small>${label}</small></div><button class="btn btn-small" data-act="dismiss" type="button">Dismiss</button>`
    : html`<div><output>${clock(remaining)}</output><small>${label}</small></div>
        <button class="btn btn-small" data-act="pause" type="button">${paused ? 'Resume' : 'Pause'}</button>
        <button class="btn btn-small" data-act="stop" type="button">Stop</button>`);
}

function tick() {
  if (paused) return;
  remaining = end - Date.now();
  if (remaining <= 0) return finish();
  const out = $('output', el);
  if (out) out.textContent = clock(remaining);
}

function beep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.35, 0.7].forEach((offset) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.18, ctx.currentTime + offset);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + offset + 0.28);
      osc.connect(gain).connect(ctx.destination);
      osc.start(ctx.currentTime + offset);
      osc.stop(ctx.currentTime + offset + 0.3);
    });
  } catch {
    /* audio unavailable: the visual alert still fires */
  }
}

function finish() {
  clearInterval(ticker);
  ticker = null;
  el.classList.add('done');
  draw(true);
  beep();
  navigator.vibrate?.([200, 100, 200]);
  toast(`Timer finished: ${label}`, 'success');
}

export function stopTimer() {
  clearInterval(ticker);
  ticker = null;
  el.hidden = true;
  if (el.matches(':popover-open')) el.hidePopover();
  el.classList.remove('done');
}

export function startTimer(minutes, text) {
  stopTimer();
  label = text;
  remaining = minutes * 60_000;
  end = Date.now() + remaining;
  paused = false;
  el.hidden = false;
  el.showPopover?.(); // top layer: stays visible above open modal dialogs (controls work once the dialog closes)
  draw();
  ticker = setInterval(tick, 250);
}

el.addEventListener('click', (e) => {
  const act = e.target.closest('[data-act]')?.dataset.act;
  if (act === 'stop' || act === 'dismiss') stopTimer();
  if (act === 'pause') {
    paused = !paused;
    if (paused) remaining = end - Date.now();
    else end = Date.now() + remaining;
    draw();
  }
});
