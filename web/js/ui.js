// Shared UI plumbing: screens, dialogs, toasts, unlock banner, small builders.
import { h, $, $all, clear } from './dom.js';
import { icon } from './icons.js';

// ---------------------------------------------------------------- screens
const screenListeners = new Set();
export function onScreen(fn) { screenListeners.add(fn); }

export function showScreen(name, { focus = true } = {}) {
  for (const el of $all('.screen')) el.hidden = el.dataset.screen !== name;
  document.body.dataset.screen = name;
  for (const el of $all('[data-ctx]')) el.hidden = !el.dataset.ctx.split(' ').includes(name);
  const top = $('#topbar');
  if (top) top.hidden = name === 'onboard';
  for (const fn of screenListeners) fn(name);
  if (focus) {
    const head = $(`.screen[data-screen="${name}"] [data-autofocus]`);
    if (head) head.focus({ preventScroll: true });
  }
  window.scrollTo(0, 0);
}

/** Readiness signal (SPEC v1.1/v1.2): idle | streaming | saving | saved. */
export function setStream(v) { document.body.dataset.stream = v; }
export function streamState() { return document.body.dataset.stream || 'idle'; }

export function currentScreen() { return document.body.dataset.screen || ''; }

// ---------------------------------------------------------------- dialogs
export function openDialog(dlg, focusEl) {
  if (!dlg) return;
  if (!dlg.open) {
    if (typeof dlg.showModal === 'function') dlg.showModal();
    else dlg.setAttribute('open', '');
  }
  document.body.classList.add('has-dialog');
  if (focusEl) setTimeout(() => focusEl.focus(), 30);
}

export function closeDialog(dlg) {
  if (dlg && dlg.open) dlg.close();
}

/** Wire common dialog behaviour once: close buttons, backdrop click, body class. */
export function wireDialog(dlg, { onClose, backdropClose = true } = {}) {
  dlg.addEventListener('close', () => {
    if (!$all('dialog[open]').length) document.body.classList.remove('has-dialog');
    if (onClose) onClose();
  });
  if (backdropClose) {
    dlg.addEventListener('click', (e) => {
      if (e.target === dlg) dlg.close();
    });
  }
  for (const b of $all('[data-close]', dlg)) b.addEventListener('click', () => dlg.close());
}

// ---------------------------------------------------------------- toasts + live region
export function toast(message, { tone = 'info', action = null, timeout = 4200, mascotEl = null } = {}) {
  const region = $('#toasts');
  if (!region) return null;
  const t = h('div', { class: `toast toast-${tone}`, role: tone === 'error' ? 'alert' : 'status' },
    mascotEl ? h('span', { class: 'toast-mascot', 'aria-hidden': 'true' }, mascotEl) : null,
    h('span', { class: 'toast-msg', text: message }),
    action ? h('button', { type: 'button', class: 'pill pill-dark pill-sm', onclick: () => { action.run(); t.remove(); } }, action.label) : null,
  );
  region.appendChild(t);
  requestAnimationFrame(() => t.classList.add('is-in'));
  setTimeout(() => { t.classList.remove('is-in'); setTimeout(() => t.remove(), 300); }, timeout);
  return t;
}

// ---------------------------------------------------------------- STT context corrections note (SPEC v1.3)
let sttNoteTimer = 0;
const STT_NOTE_MS = 20000; // never auto-dismissed under 5s; pauses while hovered or focused

/** Polite, dismissible note listing words the local STT fixed using context. */
export function correctionsNote(corrections) {
  const list = Array.isArray(corrections) ? corrections.filter((c) => c && (c.from || c.to)) : [];
  const region = $('#toasts');
  const old = $('#stt-note');
  if (old) old.remove();
  clearTimeout(sttNoteTimer);
  if (!region || !list.length) return null;

  const n = list.length;
  const listId = 'stt-note-list';
  const items = h('ul', { class: 'stt-note-list', id: listId, hidden: true, 'data-testid': 'stt-corrections-list' },
    ...list.map((c) => h('li', { class: 'stt-note-item' },
      h('span', { class: 'stt-from', text: c.from }),
      h('span', { class: 'stt-arrow', 'aria-hidden': 'true', text: ' → ' }),
      h('span', { class: 'sr-only', text: ' changed to ' }),
      h('span', { class: 'stt-to', text: c.to }),
    )),
  );
  const toggle = h('button', {
    type: 'button', class: 'pill pill-ghost pill-xs stt-note-toggle',
    'aria-expanded': 'false', 'aria-controls': listId, 'data-testid': 'stt-corrections-toggle',
    onclick: () => {
      const open = items.hidden;
      items.hidden = !open;
      toggle.setAttribute('aria-expanded', String(open));
      toggle.textContent = open ? 'Hide changes' : 'Show changes';
      hold();
    },
  }, 'Show changes');
  const dismiss = () => { clearTimeout(sttNoteTimer); note.remove(); };
  const note = h('div', { class: 'stt-note', id: 'stt-note', role: 'status', 'data-testid': 'stt-corrections' },
    h('p', { class: 'stt-note-msg', text: `Fixed ${n} ${n === 1 ? 'word' : 'words'} using your context` }),
    items,
    h('div', { class: 'stt-note-actions' },
      toggle,
      h('button', { type: 'button', class: 'pill pill-dark pill-xs', onclick: dismiss, 'aria-label': 'Dismiss transcription fixes note' }, 'Dismiss'),
    ),
  );
  let held = false;
  function hold() { held = true; clearTimeout(sttNoteTimer); }
  const arm = () => { if (!held) { clearTimeout(sttNoteTimer); sttNoteTimer = setTimeout(dismiss, STT_NOTE_MS); } };
  note.addEventListener('mouseenter', () => clearTimeout(sttNoteTimer));
  note.addEventListener('mouseleave', arm);
  note.addEventListener('focusin', () => clearTimeout(sttNoteTimer));
  note.addEventListener('focusout', (e) => { if (!note.contains(e.relatedTarget)) arm(); });
  note.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); dismiss(); } });
  region.appendChild(note);
  arm();
  return note;
}

export function announce(msg) {
  const live = $('#sr-live');
  if (!live) return;
  live.textContent = '';
  setTimeout(() => { live.textContent = msg; }, 40);
}

export function errorToast(err, fallback = 'Something went wrong.') {
  const msg = (err && err.message) || fallback;
  toast(msg, { tone: 'error', timeout: 5200 });
}

// ---------------------------------------------------------------- unlock banner
export function unlockBanner(name, onEquip) {
  const host = $('#banner-host');
  if (!host) return;
  clear(host);
  const close = () => { banner.classList.remove('is-in'); setTimeout(() => banner.remove(), 320); };
  const banner = h('div', { class: 'unlock-banner', 'data-testid': 'unlock-toast', role: 'status' },
    h('span', { class: 'unlock-spark', 'aria-hidden': 'true' }, '✦'),
    h('span', { class: 'unlock-text' }, 'New Item Unlocked: ', h('strong', { text: name })),
    h('button', { type: 'button', class: 'pill pill-dark pill-sm', onclick: () => { onEquip(); close(); } }, 'Equip Now'),
    h('button', { type: 'button', class: 'icon-btn icon-btn-sm', 'aria-label': 'Dismiss unlock message', onclick: close }, icon('close', 16)),
  );
  host.appendChild(banner);
  requestAnimationFrame(() => banner.classList.add('is-in'));
  setTimeout(close, 9000);
}

// ---------------------------------------------------------------- builders
/** Pill button: glyph (decorative) + label (collapses to sr-only on narrow screens when `compact`). */
export function pill(label, { glyph = null, cls = '', compact = false, ...attrs } = {}) {
  return h('button', { type: 'button', class: `pill ${cls}`.trim(), ...attrs },
    glyph ? h('span', { class: 'g', 'aria-hidden': 'true' }, glyph) : null,
    h('span', { class: compact ? 'lbl lbl-compact' : 'lbl' }, label),
  );
}

export function fmtDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso || '');
  if (!m) return iso || '';
  const d = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
  return d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }) + ' · ' + m[4] + ':' + m[5];
}

export function download(filename, text, type = 'application/json') {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = h('a', { href: url, download: filename, hidden: true });
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 500);
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = h('textarea', { class: 'sr-only', 'aria-hidden': 'true' });
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch { ok = false; }
    ta.remove();
    return ok;
  }
}
