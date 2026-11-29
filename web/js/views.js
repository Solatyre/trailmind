// Screen 3 (Structured Workspace): Mind-map toolbar & follow-up speech bubble +
// right-hand stacked cards (Checklist + Table/CSV/MD, Calendar & Conflicts, Drafts).
import { h, clear, $, parseIso, fmtTime, fmtDay } from './dom.js';
import { api } from './api.js';
import { state, look, openGaps } from './store.js';
import { mascot } from './companion.js';
import { icon } from './icons.js';
import { burst } from './confetti.js';
import { createRecognizer, voiceSupport } from './voice.js';
import { toast, errorToast, announce, copyText } from './ui.js';

let tableView = false;
let draftTone = 'friendly';
let draftTaskId = null;
let draftCache = null; // {key, data}
let activeRec = null;

function isCommsTask(t) {
  return /\b(email|mail|text|message|reply|call|dm|whatsapp|sms|send)\b/i.test(t.text) || !!t.who;
}

function sortedTasks(dump) {
  const list = [...(dump.tasks || [])];
  const top = new Set(dump.top3 || []);
  list.sort((a, b) => {
    if (a.status !== b.status) return a.status === 'done' ? 1 : -1;
    if (a.priority !== b.priority) return a.priority - b.priority;
    if (top.has(a.id) !== top.has(b.id)) return top.has(a.id) ? -1 : 1;
    return a.id - b.id;
  });
  return list;
}

// ---------------------------------------------------------------- mind-map toolbar & follow-up
export function renderMapChrome(mm, actions) {
  const bar = $('#mm-toolbar');
  if (bar && !bar.dataset.wired) {
    bar.dataset.wired = '1';
    const panBtn = h('button', { type: 'button', class: 'pill pill-white pill-sm', 'aria-pressed': 'false', onclick: () => {
      const on = mm.togglePan();
      panBtn.setAttribute('aria-pressed', String(on));
      panBtn.classList.toggle('is-active', on);
    } }, icon('pan', 15), h('span', { class: 'lbl' }, 'Pan'));
    bar.append(
      h('button', { type: 'button', class: 'pill pill-white pill-sm', onclick: () => mm.zoomIn(), 'aria-label': 'Zoom in' }, icon('plus', 15), h('span', { class: 'lbl' }, 'Zoom +')),
      h('button', { type: 'button', class: 'pill pill-white pill-sm', onclick: () => mm.zoomOut(), 'aria-label': 'Zoom out' }, icon('minus', 15), h('span', { class: 'lbl' }, 'Zoom −')),
      panBtn,
      h('button', { type: 'button', class: 'pill pill-dark pill-sm', onclick: () => actions.openAddNode() }, icon('plus', 15), h('span', { class: 'lbl' }, 'Add Node')),
    );
  }

  const dump = state.dump;
  const conflictCount = (state.schedule && state.schedule.conflicts) ||
    (dump ? dump.gaps.filter((g) => !g.resolved && (g.kind === 'overlap' || g.kind === 'contradiction')).length : 0);
  const pill = $('#overlap-pill');
  if (pill) {
    pill.hidden = conflictCount === 0;
    pill.textContent = `⚠ ${conflictCount} ${conflictCount === 1 ? 'item overlaps' : 'items overlap'}`;
  }

  const dockMascot = $('#mm-dock-mascot');
  if (dockMascot) {
    clear(dockMascot);
    dockMascot.appendChild(mascot(look({ state: openGaps().length ? 'waving' : 'idle', size: 78, decorative: true })));
  }

  renderFollowup(actions);
}

function renderFollowup(actions) {
  const host = $('#followup');
  if (!host) return;
  clear(host);
  const gaps = openGaps().filter((g) => !state.dismissedGaps.has(g.id));
  if (!gaps.length) {
    const allOpen = openGaps();
    if (!allOpen.length) return;
    host.appendChild(h('button', {
      type: 'button', class: 'pill pill-white pill-sm',
      onclick: () => { state.dismissedGaps.clear(); renderFollowup(actions); },
    }, `Show ${allOpen.length} follow-up ${allOpen.length === 1 ? 'question' : 'questions'}`));
    return;
  }

  // Prefer conversational who/when/why/how gaps in the buddy bubble, falling back to any gap.
  const g = gaps.find((x) => ['who', 'when', 'why', 'how'].includes(x.kind)) || gaps[0];
  let showReplyBox = false;
  const replyWrap = h('div', { class: 'fu-reply', hidden: true });
  const input = h('input', { type: 'text', class: 'fu-input', placeholder: 'Type or speak your answer…', 'aria-label': 'Answer follow-up question', maxlength: 500 });

  async function submitAnswer(val) {
    const text = (val || '').trim();
    if (!text) return;
    try {
      const updated = await api.answer(state.dump.id, g.id, text);
      announce('Got it, updated your plan.');
      toast('Plan updated.', { tone: 'ok' });
      await actions.applyDump(updated);
    } catch (err) {
      errorToast(err);
    }
  }

  const replyForm = h('form', { class: 'fu-form', onsubmit: (e) => { e.preventDefault(); submitAnswer(input.value); } },
    input,
    h('button', { type: 'submit', class: 'pill pill-dark pill-sm' }, 'Save'),
  );
  replyWrap.appendChild(replyForm);

  const optsRow = g.options && g.options.length
    ? h('div', { class: 'fu-opts' }, ...g.options.slice(0, 4).map((o) =>
        h('button', { type: 'button', class: 'chip', onclick: () => submitAnswer(o) }, o),
      ))
    : null;

  const replyBtn = h('button', {
    type: 'button', class: 'pill pill-dark pill-sm',
    onclick: () => {
      showReplyBox = true;
      replyWrap.hidden = false;
      input.focus();
      if (voiceSupport().stt) {
        if (activeRec) { activeRec.stop(); activeRec = null; }
        replyBtn.textContent = 'Listening…';
        activeRec = createRecognizer({
          continuous: false,
          onInterim: (t) => { input.value = t; },
          onFinal: (t) => { input.value = t; submitAnswer(t); },
          onEnd: () => { replyBtn.textContent = '🎙️ Reply Aloud'; activeRec = null; },
          onError: () => { replyBtn.textContent = '🎙️ Reply Aloud'; activeRec = null; },
        });
        if (activeRec) activeRec.start();
      }
    },
  }, h('span', { class: 'g', 'aria-hidden': 'true' }, '🎙️'), 'Reply Aloud');

  const bubble = h('div', { class: 'speech-bubble', 'data-testid': 'radar-item' },
    h('p', { class: 'fu-kicker', text: `Quick one · ${gaps.length} open` }),
    h('p', { class: 'fu-q', text: g.question }),
    optsRow,
    replyWrap,
    h('div', { class: 'fu-actions' },
      replyBtn,
      h('button', {
        type: 'button', class: 'pill pill-ghost pill-sm',
        onclick: () => { state.dismissedGaps.add(g.id); renderFollowup(actions); },
      }, 'Later'),
    ),
  );
  host.appendChild(bubble);
}

// ---------------------------------------------------------------- Checklist Card
export function renderTasksCard(actions) {
  const host = $('#card-tasks');
  const dump = state.dump;
  if (!host || !dump) return;
  clear(host);

  const tasks = sortedTasks(dump);
  const doneCount = tasks.filter((t) => t.status === 'done').length;
  const stressed = dump.stress && dump.stress.level && dump.stress.level !== 'calm';

  const switcher = h('div', { class: 'export-pills', role: 'group', 'aria-label': 'Table and export tools' },
    h('button', {
      type: 'button',
      class: `pill pill-ghost pill-xs${tableView ? ' is-active' : ''}`,
      'aria-pressed': String(tableView),
      onclick: () => { tableView = !tableView; renderTasksCard(actions); },
    }, tableView ? 'List' : 'Table'),
    h('a', { class: 'pill pill-ghost pill-xs', href: api.exportUrl(dump.id, 'csv'), download: '', 'data-testid': 'export-csv' }, 'CSV'),
    h('a', { class: 'pill pill-ghost pill-xs', href: api.exportUrl(dump.id, 'md'), download: '', 'data-testid': 'export-md' }, 'MD'),
  );

  const peek = h('div', { class: 'peek-mascot', 'aria-hidden': 'true' },
    mascot(look({ state: doneCount === tasks.length && tasks.length ? 'waving' : 'idle', size: 46, face: true, decorative: true })),
  );

  const head = h('div', { class: 'card-head' },
    h('div', { class: 'card-head-left' },
      h('span', { class: 'badge badge-sage' }, '✓ Checklist'),
      h('span', { class: 'card-count', text: `${doneCount}/${tasks.length}` }),
    ),
    h('div', { class: 'card-head-right' }, switcher, peek),
  );
  host.appendChild(head);

  if (stressed) {
    const voiceNote = dump.stress && dump.stress.voice_detected
      ? 'Your voice sounded a bit rushed — urgent things are at the top.'
      : 'Sounds like a lot right now. Urgent things are at the top.';
    host.appendChild(h('div', { class: 'calm-note', role: 'note' },
      h('span', { class: 'g', 'aria-hidden': 'true' }, '🌿'),
      h('span', { class: 'calm-note-txt', text: voiceNote }),
      actions.openDestress
        ? h('button', { type: 'button', class: 'pill pill-white pill-xs', onclick: () => actions.openDestress() }, '☾ De-Stress')
        : null,
    ));
  }

  if (!tasks.length) {
    host.appendChild(h('p', { class: 'muted', text: 'No tasks detected in this dump yet.' }));
    return;
  }

  if (tableView) {
    const tbl = h('div', { class: 'table-wrap' },
      h('table', { class: 'grid-table' },
        h('thead', null, h('tr', null,
          h('th', { scope: 'col' }, 'Done'),
          h('th', { scope: 'col' }, 'Task'),
          h('th', { scope: 'col' }, 'Who'),
          h('th', { scope: 'col' }, 'When'),
          h('th', { scope: 'col' }, 'Priority'),
        )),
        h('tbody', null, ...tasks.map((t) => {
          const cb = taskCheckbox(t, actions);
          return h('tr', { 'data-testid': 'task-card', class: t.status === 'done' ? 'is-done' : '' },
            h('td', null, cb),
            h('td', { text: t.text }),
            h('td', { text: t.who || '—' }),
            h('td', { text: t.when_label || '—' }),
            h('td', { text: t.priority === 1 ? 'High' : t.priority === 2 ? 'Normal' : 'Low' }),
          );
        })),
      ),
    );
    host.appendChild(tbl);
    return;
  }

  const list = h('ul', { class: 'task-list' }, ...tasks.map((t) => {
    const cb = taskCheckbox(t, actions);
    const meta = [];
    if (t.who) meta.push(h('span', { class: 'meta-chip', text: t.who }));
    if (t.when_label) meta.push(h('span', { class: 'meta-chip', text: t.when_label }));
    if (t.priority === 1 && t.status !== 'done') {
      meta.push(h('span', { class: 'tag-high', text: '⚠ High Priority' }));
    }
    return h('li', { class: `task-row${t.status === 'done' ? ' is-done' : ''}`, 'data-testid': 'task-card', 'data-task': t.id },
      cb,
      h('div', { class: 'task-body' },
        h('span', { class: 'task-text', text: t.text }),
        meta.length ? h('div', { class: 'task-meta' }, ...meta) : null,
      ),
    );
  }));
  host.appendChild(list);
}

function taskCheckbox(t, actions) {
  const id = `chk-${t.id}`;
  const input = h('input', {
    type: 'checkbox',
    id,
    class: 'task-check',
    checked: t.status === 'done',
    'aria-label': `Mark "${t.text}" as ${t.status === 'done' ? 'to do' : 'done'}`,
    onchange: async (ev) => {
      const next = ev.target.checked ? 'done' : 'todo';
      const rect = ev.target.getBoundingClientRect();
      try {
        await api.patchTask(t.id, { status: next });
        if (next === 'done') {
          burst(rect.left + rect.width / 2, rect.top + rect.height / 2, 75);
          toast('Task done! Nice one.', {
            tone: 'ok',
            timeout: 2600,
            mascotEl: mascot(look({ state: 'waving', size: 32, face: true, decorative: true })),
          });
          announce(`Completed ${t.text}`);
        }
        await actions.refreshDump();
      } catch (err) {
        ev.target.checked = t.status === 'done';
        errorToast(err);
      }
    },
  });
  return h('label', { class: 'check-wrap', for: id }, input, h('span', { class: 'check-box', 'aria-hidden': 'true' }));
}

// ---------------------------------------------------------------- Calendar & Conflicts Card
export function renderCalendarCard(actions) {
  const host = $('#card-cal');
  const dump = state.dump;
  if (!host || !dump) return;
  clear(host);

  const byId = new Map((dump.tasks || []).map((t) => [t.id, t]));
  const blocks = (state.schedule && state.schedule.blocks) || [];
  const conflictBlocks = blocks.filter((b) => b.conflict);
  const contradictions = (dump.gaps || []).filter((g) => !g.resolved && g.kind === 'contradiction');

  host.appendChild(h('div', { class: 'card-head' },
    h('div', { class: 'card-head-left' },
      h('span', { class: 'badge badge-amber' }, '📅 Calendar'),
    ),
    h('a', { class: 'pill pill-ghost pill-xs', href: api.exportUrl(dump.id, 'ics'), download: '', 'data-testid': 'export-ics' }, '+ Download .ics'),
  ));

  // Overlap alert card
  if (conflictBlocks.length) {
    const names = conflictBlocks.map((b) => (byId.get(b.task_id) || {}).text || 'Task').slice(0, 2);
    const when = fmtTime(parseIso(conflictBlocks[0].start_iso));
    host.appendChild(h('div', { class: 'alert-rose', role: 'alert', 'data-testid': 'timeline-conflict' },
      h('p', { class: 'alert-title', text: `⚠ Conflict: Overlaps at ${when || 'the same time'}` }),
      h('p', { class: 'alert-body', text: `${names.join(' overlaps with ')}.` }),
      h('div', { class: 'alert-actions' },
        h('button', {
          type: 'button', class: 'pill pill-dark pill-sm', 'data-testid': 'resolve-overlaps',
          onclick: async () => {
            try {
              const res = await api.resolveOverlaps(dump.id);
              toast(`Moved ${res.moved.length || 1} item to clear the clash.`, { tone: 'ok' });
              announce('Schedule conflict resolved.');
              await actions.refreshDump();
            } catch (err) {
              errorToast(err);
            }
          },
        }, 'Pick Another Time'),
      ),
    ));
  }

  // Contradiction alert cards
  for (const c of contradictions) {
    host.appendChild(h('div', { class: 'alert-rose', role: 'alert' },
      h('p', { class: 'alert-title', text: '⚠ Contradiction detected in speech' }),
      h('p', { class: 'alert-body', text: c.question }),
      c.options && c.options.length ? h('div', { class: 'alert-actions' }, ...c.options.map((opt) =>
        h('button', {
          type: 'button', class: 'pill pill-white pill-sm',
          onclick: async () => {
            try {
              const updated = await api.answer(dump.id, c.id, opt);
              toast(`Set to ${opt}.`, { tone: 'ok' });
              await actions.applyDump(updated);
            } catch (err) {
              errorToast(err);
            }
          },
        }, `Use ${opt}`),
      )) : null,
    ));
  }

  // Time blocks + dated deadlines
  const scheduled = blocks.map((b) => {
    const t = byId.get(b.task_id);
    const sDate = parseIso(b.start_iso);
    const eDate = parseIso(b.end_iso);
    return { t, start: sDate, end: eDate, conflict: b.conflict };
  }).filter((x) => x.t);

  const datedOnly = (dump.tasks || []).filter((t) => t.when_iso && !blocks.some((b) => b.task_id === t.id));

  if (!scheduled.length && !datedOnly.length) {
    host.appendChild(h('p', { class: 'muted', text: 'No times locked in yet. Add a time to any task to see it here.' }));
    return;
  }

  const list = h('ul', { class: 'cal-list' });
  for (const item of scheduled) {
    const timeStr = item.start ? `${fmtTime(item.start)}–${fmtTime(item.end)}` : '';
    const dayStr = item.start ? fmtDay(item.start) : '';
    const li = h('li', {
      class: `cal-row${item.conflict ? ' is-conflict' : ''}${item.t.status === 'done' ? ' is-done' : ''}`,
      'data-testid': item.conflict ? 'timeline-conflict' : 'cal-block',
    },
      h('span', { class: 'cal-time', text: timeStr }),
      h('div', { class: 'cal-body' },
        h('span', { class: 'cal-title', text: item.t.text }),
        h('span', { class: 'cal-day', text: dayStr }),
      ),
    );
    list.appendChild(li);
  }
  for (const t of datedOnly) {
    list.appendChild(h('li', { class: `cal-row cal-deadline${t.status === 'done' ? ' is-done' : ''}` },
      h('span', { class: 'cal-time', text: t.when_label || 'Due' }),
      h('div', { class: 'cal-body' },
        h('span', { class: 'cal-title', text: t.text }),
      ),
    ));
  }
  host.appendChild(list);
}

// ---------------------------------------------------------------- Draft Card
export async function renderDraftCard() {
  const host = $('#card-draft');
  const dump = state.dump;
  if (!host || !dump) return;
  clear(host);

  const tasks = dump.tasks || [];
  const comms = tasks.filter(isCommsTask);
  const pool = comms.length ? comms : tasks;
  if (!pool.length) {
    host.appendChild(h('div', { class: 'card-head' }, h('span', { class: 'badge badge-sky' }, '✉ Draft')));
    host.appendChild(h('p', { class: 'muted', text: 'Mention emailing or texting someone and a draft will appear here.' }));
    return;
  }

  if (!pool.some((t) => t.id === draftTaskId)) draftTaskId = pool[0].id;
  const task = pool.find((t) => t.id === draftTaskId) || pool[0];

  const toneBar = h('div', { class: 'seg seg-sm', role: 'group', 'aria-label': 'Draft tone' },
    ...['friendly', 'concise', 'formal'].map((tone) =>
      h('button', {
        type: 'button',
        class: `seg-btn${draftTone === tone ? ' is-active' : ''}`,
        'aria-pressed': String(draftTone === tone),
        onclick: () => { draftTone = tone; renderDraftCard(); },
      }, tone[0].toUpperCase() + tone.slice(1)),
    ),
  );

  host.appendChild(h('div', { class: 'card-head' },
    h('div', { class: 'card-head-left' }, h('span', { class: 'badge badge-sky' }, '✉ Draft')),
    toneBar,
  ));

  if (pool.length > 1) {
    const sel = h('select', {
      class: 'draft-select',
      'aria-label': 'Choose message to draft',
      onchange: (e) => { draftTaskId = Number(e.target.value); renderDraftCard(); },
    }, ...pool.map((t) => h('option', { value: t.id, selected: t.id === task.id }, t.text.slice(0, 60))));
    host.appendChild(sel);
  }

  const key = `${dump.id}:${task.id}:${draftTone}`;
  let data = draftCache && draftCache.key === key ? draftCache.data : null;
  if (!data) {
    try {
      data = await api.draft(dump.id, task.id, draftTone);
      draftCache = { key, data };
    } catch (err) {
      host.appendChild(h('p', { class: 'muted', text: 'Could not generate a draft for this item.' }));
      return;
    }
  }
  // Guard against stale async render if user switched dump while awaiting.
  if (!state.dump || state.dump.id !== dump.id) return;

  const toVal = (data.email && data.email.to_hint) || task.who || 'Recipient';
  const subjInput = h('input', { type: 'text', class: 'draft-subj', value: (data.email && data.email.subject) || task.text, 'aria-label': 'Email subject' });
  const bodyArea = h('textarea', { class: 'draft-body', rows: 4, 'aria-label': 'Draft message' });
  bodyArea.value = (data.email && data.email.body) || '';

  const mailLink = h('a', { class: 'pill pill-ghost pill-sm', href: data.mailto || '#' }, icon('mail', 15), 'Open in Mail');
  const smsLink = h('a', { class: 'pill pill-ghost pill-sm', href: data.sms_uri || '#' }, icon('chat', 15), 'Send as Text');

  const syncLinks = () => {
    const s = encodeURIComponent(subjInput.value);
    const b = encodeURIComponent(bodyArea.value);
    mailLink.setAttribute('href', `mailto:?subject=${s}&body=${b}`);
    smsLink.setAttribute('href', `sms:?&body=${b}`);
  };
  subjInput.addEventListener('input', syncLinks);
  bodyArea.addEventListener('input', syncLinks);

  host.append(
    h('div', { class: 'draft-meta' },
      h('div', { class: 'draft-line' }, h('span', { class: 'draft-k' }, 'To:'), h('span', { class: 'draft-v', text: toVal })),
      h('div', { class: 'draft-line' }, h('span', { class: 'draft-k' }, 'Subject:'), subjInput),
    ),
    bodyArea,
    h('div', { class: 'draft-actions' },
      h('button', {
        type: 'button', class: 'pill pill-dark pill-sm',
        onclick: async () => {
          const ok = await copyText(`${subjInput.value}\n\n${bodyArea.value}`);
          toast(ok ? 'Draft copied.' : 'Copy failed — select the text to copy.', { tone: ok ? 'ok' : 'error' });
        },
      }, icon('copy', 15), 'Copy Text'),
      mailLink,
      smsLink,
    ),
  );
}
