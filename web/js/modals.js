// Screens 3E (De-Stress), 4 (Wardrobe), 5 (Walk & Talk), 6 (Memory Vault), 7 (Send to Phone).
import { h, clear, $, sleep, reducedMotion } from './dom.js';
import { api, isMissingRoute } from './api.js';
import { state, setState, prefs, look, openGaps } from './store.js';
import { mascot, COLORS, displayName } from './companion.js';
import { icon } from './icons.js';
import { burst } from './confetti.js';
import { speak, stopSpeaking, createRecognizer, voiceSupport } from './voice.js';
import { openDialog, closeDialog, wireDialog, toast, errorToast, announce, fmtDate, download, copyText, setStream, streamState } from './ui.js';

/** Parse a trusted local /api/qr.svg string into an SVGElement without innerHTML. */
function parseSvgString(svgText) {
  const doc = new DOMParser().parseFromString(svgText, 'image/svg+xml');
  const root = doc.documentElement;
  if (!root || root.nodeName.toLowerCase() !== 'svg') return null;
  return document.importNode(root, true);
}

/** Local deterministic 3-step ADHD micro-breakdown (zero cloud). */
function microStepsFor(task) {
  const txt = (task && task.text) || '';
  const low = txt.toLowerCase();
  const who = task && task.who ? task.who : 'them';
  if (/\b(email|mail|reply)\b/.test(low)) {
    return [
      `Open the draft TrailMind already wrote for ${who}`,
      'Glance over 1–2 details (no need to make it perfect)',
      'Hit send and close the tab',
    ];
  }
  if (/\b(text|message|dm|whatsapp|sms)\b/.test(low)) {
    return [
      `Open your messages to ${who}`,
      'Paste or tweak the 1-line draft in Drafts',
      'Tap send — done in 30 seconds',
    ];
  }
  if (/\b(call|phone|ring)\b/.test(low)) {
    return [
      `Write 2 bullet points you want to cover with ${who}`,
      'Find a quiet spot and dial',
      'Jot any follow-up right back into TrailMind',
    ];
  }
  if (/\b(write|report|essay|thesis|dissertation|coursework|assignment|chapter|draft|slides|review|study|revise|revision|notes|reading)\b/.test(low)) {
    return [
      'Open the file and type 3 rough bullet headings only',
      'Fill in just the easiest bullet for 2 minutes',
      'Save — momentum beats perfection',
    ];
  }
  if (/\b(pack|charge|boots|tent|gps|bag|kit)\b/.test(low)) {
    return [
      'Put the item in plain sight by the door',
      'Check battery / zip / essentials for 30 seconds',
      'Tick it off so your brain can let go',
    ];
  }
  if (/\b(buy|shop|grocer|pick up|order)\b/.test(low)) {
    return [
      'Check if you already have any of it at home',
      'Grab the exact item (skip browsing)',
      'Put it straight in your bag or basket',
    ];
  }
  return [
    `Open or grab the first thing needed for “${txt.slice(0, 42)}${txt.length > 42 ? '…' : ''}”`,
    'Do just the first 2 minutes — messy is fine',
    'Pause and decide if you want to finish or tick a win',
  ];
}

// ================================================================ Screen 3E: De-Stress
export function createDestress(dlg, actions) {
  let showSteps = false;
  let checkedSteps = new Set();
  let lastTaskId = null;
  let focusTaskId = null;
  let ventSingleStep = false;
  let timerSec = 0;
  let timerId = 0;

  function stopTimer() {
    if (timerId) { clearInterval(timerId); timerId = 0; }
  }

  wireDialog(dlg, { onClose: () => { stopTimer(); timerSec = 0; focusTaskId = null; ventSingleStep = false; } });

  function fmtTimer(s) {
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${String(r).padStart(2, '0')}`;
  }

  function render() {
    clear(dlg);
    const dump = state.dump;
    const tasks = (dump && dump.tasks) || [];
    const byId = new Map(tasks.map((t) => [t.id, t]));
    const todo = tasks.filter((t) => t.status !== 'done');
    const ordered = [];
    for (const id of (dump && dump.top3) || []) {
      const t = byId.get(id);
      if (t && t.status !== 'done') ordered.push(t);
    }
    for (const t of todo) if (!ordered.some((x) => x.id === t.id)) ordered.push(t);
    const picked = focusTaskId != null ? ordered.find((t) => t.id === focusTaskId) : null;
    const primary = picked || ordered[0] || null;
    const nextUp = (!ventSingleStep && primary) ? ordered.filter((t) => t.id !== primary.id).slice(0, 2) : [];

    if (!primary || primary.id !== lastTaskId) {
      lastTaskId = primary ? primary.id : null;
      showSteps = false;
      checkedSteps = new Set();
    }

    const topBar = h('div', { class: 'ds-top' },
      h('button', { type: 'button', class: 'pill pill-slate', onclick: () => closeDialog(dlg) },
        h('span', { class: 'g', 'aria-hidden': 'true' }, '☾'), 'De-Stress Mode on',
      ),
    );

    const buddy = h('div', { class: 'ds-mascot' },
      mascot(look({ state: 'destress', size: 176, label: 'Trail buddy relaxing with headphones and a warm mug' })),
    );

    let microBox = null;
    if (primary && showSteps) {
      const steps = microStepsFor(primary);
      microBox = h('ul', { class: 'ds-steps', 'aria-label': 'Tiny starter steps' },
        ...steps.map((st, idx) => {
          const done = checkedSteps.has(idx);
          return h('li', { class: `ds-step${done ? ' is-done' : ''}` },
            h('label', { class: 'ds-step-lbl' },
              h('input', {
                type: 'checkbox',
                checked: done,
                onchange: (ev) => {
                  if (ev.target.checked) checkedSteps.add(idx);
                  else checkedSteps.delete(idx);
                  if (checkedSteps.size === steps.length) {
                    const r = ev.target.getBoundingClientRect();
                    burst(r.left, r.top, 45);
                    toast('Three steps done. Ready to mark this task complete.', { tone: 'ok' });
                  }
                  render();
                },
              }),
              h('span', { text: st }),
            ),
          );
        }),
      );
    }

    const timerLabel = () => (timerId ? `⏱ ${fmtTimer(timerSec)} · Pause` : (timerSec > 0 ? `⏱ Resume ${fmtTimer(timerSec)}` : '⏱ 2-min start'));

    const helperRow = primary
      ? h('div', { class: 'ds-helpers' },
          h('button', {
            type: 'button',
            class: `pill pill-ghost pill-sm${showSteps ? ' is-active' : ''}`,
            'aria-expanded': String(showSteps),
            onclick: () => { showSteps = !showSteps; render(); },
          }, showSteps ? 'Hide tiny steps' : '✨ Break into 3 tiny steps'),
          h('button', {
            type: 'button',
            class: `pill pill-ghost pill-sm ds-timer-btn${timerId ? ' is-active' : ''}`,
            'aria-pressed': String(!!timerId),
            onclick: (ev) => {
              const btn = ev.currentTarget;
              if (timerId) {
                stopTimer();
                btn.classList.remove('is-active');
                btn.setAttribute('aria-pressed', 'false');
                btn.textContent = timerLabel();
                return;
              }
              if (timerSec <= 0) timerSec = 120;
              btn.classList.add('is-active');
              btn.setAttribute('aria-pressed', 'true');
              btn.textContent = timerLabel();
              timerId = setInterval(() => {
                timerSec -= 1;
                if (timerSec <= 0) {
                  stopTimer();
                  timerSec = 0;
                  toast('Two minutes done. Keep going or stop here.', { tone: 'ok' });
                  announce('2-minute starter timer finished.');
                }
                const liveBtn = $('.ds-timer-btn', dlg);
                if (dlg.open && liveBtn) {
                  liveBtn.classList.toggle('is-active', !!timerId);
                  liveBtn.setAttribute('aria-pressed', String(!!timerId));
                  liveBtn.textContent = timerLabel();
                }
              }, 1000);
            },
          }, timerLabel()),
          (!ventSingleStep && ordered.length > 1)
            ? h('button', {
                type: 'button',
                class: 'pill pill-ghost pill-sm',
                'data-testid': 'destress-next-task',
                onclick: () => {
                  const idx = ordered.findIndex((t) => t.id === primary.id);
                  const next = ordered[(idx + 1) % ordered.length];
                  focusTaskId = next ? next.id : null;
                  stopTimer();
                  timerSec = 0;
                  render();
                },
              }, `Next task (${ordered.findIndex((t) => t.id === primary.id) + 1}/${ordered.length}) →`)
            : null,
        )
      : null;

    const card = h('div', { class: 'ds-card' },
      h('h2', { id: 'ds-title', class: 'ds-title', text: 'Just this one thing for now.' }),
      primary
        ? h('div', { class: 'ds-focus', 'data-testid': 'destress-item' },
            h('p', { class: 'ds-task', text: primary.text }),
            (primary.who || primary.when_label)
              ? h('p', { class: 'ds-meta', text: [primary.who, primary.when_label].filter(Boolean).join(' · ') })
              : null,
            helperRow,
            microBox,
            h('div', { class: 'ds-actions' },
              h('button', {
                type: 'button', class: 'pill pill-dark pill-lg',
                onclick: async (ev) => {
                  const r = ev.currentTarget.getBoundingClientRect();
                  stopTimer();
                  timerSec = 0;
                  try {
                    await api.patchTask(primary.id, { status: 'done' });
                    burst(r.left + r.width / 2, r.top + r.height / 2, 70);
                    announce(`Completed ${primary.text}`);
                    await actions.refreshDump();
                    render();
                  } catch (err) { errorToast(err); }
                },
              }, h('span', { class: 'g', 'aria-hidden': 'true' }, '✓'), 'Mark it done'),
              h('button', {
                type: 'button',
                class: 'pill pill-ghost pill-lg',
                'data-testid': ventSingleStep ? 'vent-back-board' : null,
                onclick: () => closeDialog(dlg),
              }, ventSingleStep ? 'Back to full board' : 'Show Full List'),
            ),
          )
        : h('div', { class: 'ds-done' },
            h('p', { class: 'ds-task', text: 'You cleared everything in this dump. Take a breath.' }),
            h('button', { type: 'button', class: 'pill pill-dark pill-lg', onclick: () => closeDialog(dlg) }, 'Back to Workspace'),
          ),
      nextUp.length
        ? h('div', { class: 'ds-next' },
            h('p', { class: 'ds-next-lbl', text: 'Next up when you are ready' }),
            h('ul', { class: 'ds-next-list' }, ...nextUp.map((t) =>
              h('li', { class: 'ds-next-item', 'data-testid': 'destress-item', text: t.text }),
            )),
          )
        : null,
      h('p', { class: 'ds-foot', text: 'Everything else is safe in your vault.' }),
    );

    dlg.append(h('div', { class: 'ds-inner' }, topBar, buddy, card));
  }

  return {
    open(taskId = null, opts = {}) {
      focusTaskId = taskId || null;
      ventSingleStep = !!(opts && opts.ventSingleStep);
      render();
      openDialog(dlg, $('.ds-card button', dlg));
    },
    refresh() { if (dlg.open) render(); },
  };
}

// ================================================================ Screen 4: Wardrobe
export function createWardrobe(dlg, actions) {
  wireDialog(dlg);
  let tab = 'hats';
  let draft = null; // local preview selection before clicking Equip

  function normalizeWardrobe() {
    const comp = state.companion || {};
    const dumps = comp.dumps || 0;
    const eq = comp.equipped || {};
    if (comp.wardrobe) return comp.wardrobe;
    // Fallback if running against an older backend without `wardrobe`.
    const unlockedIds = new Set((comp.unlocked || []).map((u) => u.id));
    const cat = comp.catalog || [];
    const mapSlot = (slot) => cat.filter((c) => c.slot === slot).map((c) => ({
      ...c, name: displayName(c), unlocked: unlockedIds.has(c.id),
      dumps_left: Math.max(0, c.unlock_at_dumps - dumps), equipped: eq[slot] === c.id,
    }));
    return {
      hats: mapSlot('hat'),
      bags: mapSlot('outfit'),
      glasses: mapSlot('glasses'),
      colors: COLORS.map((c) => ({ id: c.id, name: c.name, hex: c.fill, slot: 'color', unlock_at_dumps: 0, unlocked: true, dumps_left: 0, equipped: prefs.color === c.id })),
    };
  }

  function currentDraft() {
    if (!draft) {
      const l = look();
      draft = { hat: l.hat, bag: l.bag || l.outfit, glasses: l.glasses, color: l.color };
    }
    return draft;
  }

  function render() {
    clear(dlg);
    const wd = normalizeWardrobe();
    const d = currentDraft();
    const dumps = (state.companion && state.companion.dumps) || 0;

    const TABS = [
      { key: 'bags', label: 'Outfits', slot: 'bag' },
      { key: 'hats', label: 'Hats', slot: 'hat' },
      { key: 'glasses', label: 'Glasses', slot: 'glasses' },
      { key: 'colors', label: 'Colors', slot: 'color' },
    ];
    const activeTab = TABS.find((t) => t.key === tab) || TABS[0];
    const items = wd[activeTab.key] || [];

    const head = h('div', { class: 'modal-head' },
      h('div', null,
        h('h2', { id: 'wd-title', text: 'Wardrobe' }),
        h('p', { class: 'muted-sm', text: `${dumps} brain ${dumps === 1 ? 'dump' : 'dumps'} completed · offline unlocks` }),
      ),
      h('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close wardrobe', onclick: () => closeDialog(dlg) }, icon('close', 18)),
    );

    const preview = h('div', { class: 'wd-preview' },
      mascot(look({ state: 'waving', size: 196, color: d.color, hat: d.hat, bag: d.bag, outfit: d.bag, glasses: d.glasses, label: 'Trail buddy preview' })),
    );

    const tabBar = h('div', { class: 'wd-tabs', role: 'tablist', 'aria-label': 'Wardrobe categories' }, ...TABS.map((t) =>
      h('button', {
        type: 'button', role: 'tab', class: `pill pill-sm ${tab === t.key ? 'pill-dark' : 'pill-white'}`,
        'aria-selected': String(tab === t.key),
        onclick: () => { tab = t.key; render(); },
      }, t.label),
    ));

    const grid = h('div', { class: 'wd-grid' });

    // "None" option for removable slots
    if (activeTab.slot !== 'color') {
      const isNone = !d[activeTab.slot];
      grid.appendChild(h('button', {
        type: 'button',
        class: `wd-card${isNone ? ' is-selected' : ''}`,
        'aria-pressed': String(isNone),
        onclick: () => { d[activeTab.slot] = null; render(); },
      },
        h('span', { class: 'wd-thumb wd-thumb-none', 'aria-hidden': 'true' }, '○'),
        h('span', { class: 'wd-name', text: 'Default / None' }),
        h('span', { class: 'wd-sub', text: isNone ? 'Selected' : 'Unlocked' }),
      ));
    }

    for (const item of items) {
      const slotKey = activeTab.slot;
      const selected = d[slotKey] === item.id;
      const locked = !item.unlocked;
      const pct = item.unlock_at_dumps ? Math.min(100, Math.round((dumps / item.unlock_at_dumps) * 100)) : 100;

      let thumb;
      if (slotKey === 'color') {
        thumb = h('span', { class: 'wd-swatch', style: `background:${item.hex || '#EED7B5'}`, 'aria-hidden': 'true' });
      } else {
        const previewLook = { state: 'idle', size: 54, face: false, decorative: true, color: d.color };
        previewLook[slotKey] = item.id;
        if (slotKey === 'bag') previewLook.outfit = item.id;
        thumb = h('span', { class: `wd-thumb${locked ? ' is-locked' : ''}`, 'aria-hidden': 'true' }, mascot(previewLook));
      }

      grid.appendChild(h('button', {
        type: 'button',
        class: `wd-card${selected ? ' is-selected' : ''}${locked ? ' is-locked' : ''}`,
        disabled: locked,
        'aria-pressed': locked ? null : String(selected),
        onclick: () => { if (!locked) { d[slotKey] = item.id; render(); } },
      },
        thumb,
        h('span', { class: 'wd-name', text: displayName(item) }),
        locked
          ? h('div', { class: 'wd-lock' },
              h('span', { class: 'wd-sub', text: `${item.dumps_left} ${item.dumps_left === 1 ? 'dump' : 'dumps'} left to unlock` }),
              h('span', { class: 'wd-bar', 'aria-hidden': 'true' }, h('span', { style: `width:${pct}%` })),
            )
          : h('span', { class: 'wd-sub', text: selected ? 'Selected' : 'Unlocked' }),
      ));
    }

    const equipBtn = h('button', {
      type: 'button', class: 'pill pill-dark pill-lg',
      onclick: async () => {
        equipBtn.disabled = true;
        try {
          prefs.color = d.color;
          const comp = state.companion || {};
          const eq = comp.equipped || {};
          let latest = comp;
          // Save color + any changed slots to the backend.
          try {
            latest = await api.equip('color', d.color, d.color);
          } catch { /* older backend without color slot */ }
          for (const slot of ['hat', 'bag', 'glasses']) {
            const val = d[slot] || null;
            const prev = eq[slot] || null;
            if (val === prev) continue;
            // Legacy items (rain-jacket/fleece-hoodie/explorer-scarf) live in outfit slot.
            const realSlot = (slot === 'bag' && val && ['rain-jacket', 'fleece-hoodie', 'explorer-scarf'].includes(val)) ? 'outfit' : slot;
            try {
              latest = await api.equip(realSlot, val);
            } catch (err) {
              if (!isMissingRoute(err)) errorToast(err);
            }
          }
          setState({ companion: latest });
          actions.refreshMascots();
          toast('Buddy updated.', { tone: 'ok' });
          closeDialog(dlg);
        } finally {
          equipBtn.disabled = false;
        }
      },
    }, h('span', { class: 'g', 'aria-hidden': 'true' }, '✓'), 'Equip');

    const body = h('div', { class: 'modal-body wd-body' },
      head,
      h('div', { class: 'wd-layout' },
        h('div', { class: 'wd-left' }, preview),
        h('div', { class: 'wd-right' }, tabBar, grid),
      ),
      h('div', { class: 'modal-actions' },
        h('button', { type: 'button', class: 'pill pill-ghost', onclick: () => closeDialog(dlg) }, 'Cancel'),
        equipBtn,
      ),
    );
    dlg.appendChild(body);
  }

  return {
    open(initialTab) {
      draft = null;
      if (initialTab) tab = initialTab;
      render();
      openDialog(dlg, $('.wd-tabs button', dlg));
    },
  };
}

// ================================================================ Screen 5: Walk & Talk
export function createWalk(dlg, actions) {
  let muted = false;
  let speaking = false;
  let answering = false;
  let walkSeq = 0;
  let rec = null;
  let caption = '';
  let transcript = '';
  let activeGap = null;

  async function stopRec() {
    if (rec) {
      const r = rec;
      rec = null;
      try { await r.stop(); } catch { /* ignore */ }
    }
  }

  function stopVoice() {
    walkSeq += 1;
    speaking = false;
    stopSpeaking();
    if (rec) {
      const r = rec;
      rec = null;
      try { r.stop(); } catch { /* ignore */ }
    }
  }

  wireDialog(dlg, {
    onClose: () => {
      stopVoice();
      answering = false;
      $('#btn-walk')?.setAttribute('aria-pressed', 'false');
      // Walk & Talk capture abandoned without saving: drop back to idle.
      if (streamState() === 'streaming') setStream('idle');
    },
    backdropClose: false,
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden && dlg.open) { muted = true; stopVoice(); render(); } });

  async function submitGapAnswer(rawText, seq) {
    const clean = String(rawText || '').trim();
    if (!clean || !activeGap || !state.dump || answering || seq !== walkSeq || !dlg.open) return;
    // Guard against ambient room chatter accidentally overwriting a short who/when answer
    const wordCount = clean.split(/\s+/).length;
    if ((activeGap.kind === 'who' || activeGap.kind === 'when') && (wordCount > 7 || /\?/.test(clean))) {
      caption = `Heard background chatter — tap a chip or say a short answer for ${activeGap.kind}.`;
      render();
      if (!muted && dlg.open && seq === walkSeq) startListening(seq);
      return;
    }
    answering = true;
    await stopRec();
    if (!dlg.open || seq !== walkSeq) { answering = false; return; }
    caption = `“${clean}”`;
    render();
    setStream('saving');
    try {
      const updated = await api.answer(state.dump.id, activeGap.id, clean);
      await actions.applyDump(updated);
      if (!dlg.open || seq !== walkSeq) return;
      toast('Answer saved.', { tone: 'ok' });
      speaking = true;
      render();
      await speak('Got it, saved.');
      speaking = false;
      if (!dlg.open || seq !== walkSeq) return;
      await sleep(250);
      if (!dlg.open || seq !== walkSeq) return;
      answering = false;
      await askNextGap();
    } catch (err) {
      answering = false;
      speaking = false;
      setStream('idle');
      errorToast(err);
    }
  }

  function startListening(seq = walkSeq) {
    if (muted || speaking || answering || !dlg.open || seq !== walkSeq) return;
    if (rec) {
      const r = rec;
      rec = null;
      try { r.stop(); } catch { /* ignore */ }
    }
    if (!voiceSupport().stt) return;
    const isGap = !!(activeGap && state.dump);
    let gotReply = false;
    rec = createRecognizer({
      continuous: !isGap,
      priorText: isGap ? '' : transcript,
      dumpId: () => (state.dump ? state.dump.id : null),
      onInterim: (t) => {
        if (!dlg.open || seq !== walkSeq || speaking) return;
        caption = t;
        render();
      },
      onFinal: async (t) => {
        if (!t || !dlg.open || muted || seq !== walkSeq || speaking) return;
        if (isGap) {
          if (gotReply) return;
          gotReply = true;
          await submitGapAnswer(t, seq);
        } else {
          transcript = (transcript ? transcript + ' ' : '') + t;
          caption = transcript;
          render();
        }
      },
      onError: (code, msg) => {
        if (code === 'not-allowed' || code === 'audio-capture') {
          muted = true;
          caption = code === 'not-allowed'
            ? 'Microphone permission was blocked — allow mic access in your browser.'
            : 'No microphone detected — check your system input device.';
          render();
        } else if (msg) {
          toast(msg, { tone: 'info' });
        }
      },
    });
    if (rec) rec.start();
  }

  async function askNextGap() {
    const seq = ++walkSeq;
    await stopRec();
    stopSpeaking();
    if (!dlg.open || seq !== walkSeq) return;
    const gaps = openGaps();
    activeGap = gaps[0] || null;
    if (!activeGap) {
      speaking = false;
      render();
      return;
    }
    speaking = true;
    caption = '';
    render();
    await speak(activeGap.question);
    if (!dlg.open || seq !== walkSeq) return;
    // Brief echo-tail buffer so TTS tail never triggers the microphone.
    await sleep(250);
    if (!dlg.open || seq !== walkSeq) return;
    speaking = false;
    render();
    if (!muted) startListening(seq);
  }

  function render() {
    clear(dlg);
    const hasGap = !!activeGap;
    const isSpeaking = speaking;

    const top = h('div', { class: 'walk-top' },
      h('button', { type: 'button', class: 'pill pill-oled', onclick: () => closeDialog(dlg) },
        h('span', { class: 'g', 'aria-hidden': 'true' }, '✕'), 'Exit Walk Mode',
      ),
      transcript.trim()
        ? h('button', {
            type: 'button', class: 'pill pill-sage',
            onclick: async () => {
              if (rec) { const r = rec; rec = null; await r.stop(); }
              const text = transcript.trim();
              transcript = '';
              closeDialog(dlg);
              await actions.saveTranscript(text);
            },
          }, '✓ Save & Structure')
        : null,
    );

    const center = h('div', { class: 'walk-center' });

    if (hasGap) {
      center.append(
        h('div', { class: 'walk-buddy' },
          mascot(look({ state: isSpeaking ? 'listening' : (muted ? 'paused' : 'idle'), size: 132, decorative: true })),
        ),
        h('p', { class: 'walk-earbuds', text: isSpeaking ? '🎧 Reading aloud through your earbuds' : (muted ? 'Muted — captions paused' : 'Listening for your answer') }),
        h('h2', { id: 'walk-title', class: 'walk-caption walk-q', text: activeGap.question }),
        activeGap.options && activeGap.options.length
          ? h('div', { class: 'walk-chips' }, ...activeGap.options.slice(0, 3).map((opt) =>
              h('button', {
                type: 'button', class: 'pill pill-oled',
                onclick: () => submitGapAnswer(opt, walkSeq),
              }, opt),
            ))
          : null,
      );
    } else {
      center.append(
        h('h2', { id: 'walk-title', class: 'sr-only', text: 'Walk and Talk hands-free mode' }),
        h('p', { class: 'walk-caption', 'aria-live': 'polite', text: muted ? 'Muted — captions paused' : (caption || '…start talking whenever you are ready. I will catch every thought.') }),
      );
    }

    const micBtn = h('button', {
      type: 'button',
      class: `walk-mic${muted ? ' is-muted' : ' is-live'}`,
      'aria-pressed': String(!muted),
      'aria-label': muted ? 'Unmute microphone' : 'Mute microphone',
      onclick: () => {
        muted = !muted;
        if (muted) stopVoice();
        else startListening();
        render();
      },
    }, icon(muted ? 'micOff' : 'mic', 44));

    const hint = h('p', { class: 'walk-hint', text: muted ? 'Tap to talk again' : (voiceSupport().stt ? 'Listening on-device · tap to mute' : 'On-device mic ready · or tap a reply below') });

    const foot = h('div', { class: 'walk-foot' },
      h('button', {
        type: 'button', class: 'pill pill-oled',
        onclick: async () => {
          const seq = ++walkSeq;
          const text = activeGap ? activeGap.question : (caption || 'Ready when you are. Tell me what is on your mind.');
          await stopRec();
          stopSpeaking();
          if (!dlg.open || seq !== walkSeq) return;
          speaking = true; render();
          await speak(text);
          if (!dlg.open || seq !== walkSeq) return;
          await sleep(250);
          if (!dlg.open || seq !== walkSeq) return;
          speaking = false; render();
          if (!muted) startListening(seq);
        },
      }, icon('speaker', 16), 'Read Question Again'),
      !hasGap && !voiceSupport().stt
        ? h('button', {
            type: 'button', class: 'pill pill-oled',
            onclick: () => {
              transcript = 'Email Sam about Friday at 2pm and buy oat milk on the way home.';
              caption = '…and then I need to email Sam about Friday at 2pm, and buy oat milk on the way home';
              render();
            },
          }, '▶ Simulate Voice Caption')
        : null,
    );

    dlg.append(h('div', { class: 'walk-inner' }, top, center, h('div', { class: 'walk-mic-wrap' }, micBtn, hint), foot));
  }

  return {
    open() {
      muted = false;
      speaking = false;
      answering = false;
      walkSeq += 1;
      transcript = '';
      caption = '';
      activeGap = openGaps()[0] || null;
      $('#btn-walk')?.setAttribute('aria-pressed', 'true');
      render();
      openDialog(dlg, $('.walk-mic', dlg));
      if (activeGap) askNextGap();
      else { setStream('streaming'); startListening(); }
    },
  };
}

// ================================================================ Screen 6: Memory Vault
export function createVault(dlg, actions) {
  wireDialog(dlg);
  let query = '';
  let filter = 'all'; // all | stressed | tasks | ideas
  let items = [];
  let loading = false;

  async function load() {
    loading = true;
    render();
    try {
      const list = await api.listDumps();
      const hidden = prefs.hidden;
      const visible = (list || []).filter((d) => !hidden.has(d.id));
      // Fetch lightweight stress/idea metadata for visible dumps (capped to 20).
      items = await Promise.all(visible.slice(0, 20).map(async (d) => {
        try {
          const full = await api.getDump(d.id);
          return {
            ...d,
            stressed: full.stress && full.stress.level !== 'calm',
            hasIdeas: (full.tasks || []).some((t) => t.category === 'idea'),
            summary: (full.transcript || '').slice(0, 96),
          };
        } catch {
          return { ...d, stressed: false, hasIdeas: false, summary: '' };
        }
      }));
    } catch (err) {
      items = [];
      errorToast(err);
    } finally {
      loading = false;
      render();
    }
  }

  function filtered() {
    const q = query.trim().toLowerCase();
    return items.filter((d) => {
      if (filter === 'stressed' && !d.stressed) return false;
      if (filter === 'tasks' && !(d.task_count > 0)) return false;
      if (filter === 'ideas' && !d.hasIdeas) return false;
      if (q && !(d.title || '').toLowerCase().includes(q) && !(d.summary || '').toLowerCase().includes(q)) return false;
      return true;
    });
  }

  function render() {
    clear(dlg);
    const searchInput = h('input', {
      type: 'search', class: 'vault-search', value: query,
      placeholder: 'Search your dumps', 'aria-label': 'Search your dumps',
      oninput: (e) => { query = e.target.value; renderList(); },
    });

    const FILTERS = [
      { id: 'all', label: 'All' },
      { id: 'stressed', label: '⚠ Stressed' },
      { id: 'tasks', label: '✓ Tasks' },
      { id: 'ideas', label: '+ Ideas' },
    ];
    const chips = h('div', { class: 'vault-chips', role: 'group', 'aria-label': 'Filter saved dumps' }, ...FILTERS.map((f) =>
      h('button', {
        type: 'button', class: `chip${filter === f.id ? ' is-active' : ''}`, 'aria-pressed': String(filter === f.id),
        onclick: () => { filter = f.id; render(); },
      }, f.label),
    ));

    const listHost = h('div', { class: 'vault-list', id: 'vault-list' });

    function renderList() {
      clear(listHost);
      if (loading) {
        listHost.appendChild(h('p', { class: 'muted', text: 'Opening your vault…' }));
        return;
      }
      const rows = filtered();
      if (!rows.length) {
        listHost.appendChild(h('div', { class: 'vault-empty' },
          mascot(look({ state: 'snoozing', size: 130, decorative: true })),
          h('p', { class: 'vault-empty-title', text: items.length ? 'No matching dumps' : 'Nothing saved yet' }),
          h('p', { class: 'muted-sm', text: items.length ? 'Try another search or clear the filter.' : 'Record a quick ramble and it will live here.' }),
          h('button', { type: 'button', class: 'pill pill-dark', onclick: () => { closeDialog(dlg); actions.goHome(); } }, '🎙️ New Dump'),
        ));
        return;
      }
      for (const d of rows) {
        const card = h('article', { class: `vault-card${state.dump && state.dump.id === d.id ? ' is-current' : ''}` },
          h('button', {
            type: 'button', class: 'vault-open',
            onclick: async () => { closeDialog(dlg); await actions.openDump(d.id); },
          },
            h('div', { class: 'vault-card-top' },
              h('span', { class: 'vault-date', text: fmtDate(d.created_at) }),
              h('span', { class: `pill pill-xs pill-static ${d.stressed ? 'pill-amber' : 'pill-sage'}`, text: d.stressed ? '⚠ Stressed' : `${d.task_count} tasks` }),
            ),
            h('strong', { class: 'vault-title', text: d.title }),
            d.summary ? h('p', { class: 'vault-snip', text: d.summary + (d.summary.length >= 96 ? '…' : '') }) : null,
          ),
          h('button', {
            type: 'button', class: 'icon-btn icon-btn-sm vault-del',
            'aria-label': `Delete "${d.title}"`,
            title: 'Delete dump',
            onclick: async () => {
              try {
                await api.deleteDump(d.id);
              } catch (err) {
                if (isMissingRoute(err)) prefs.hide(d.id);
                else { errorToast(err); return; }
              }
              items = items.filter((x) => x.id !== d.id);
              toast('Dump deleted.', { tone: 'ok' });
              renderList();
            },
          }, icon('trash', 16)),
        );
        listHost.appendChild(card);
      }
    }

    renderList();

    dlg.appendChild(h('div', { class: 'drawer-body' },
      h('div', { class: 'modal-head' },
        h('h2', { id: 'vault-title', text: 'Memory Vault' }),
        h('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close vault', onclick: () => closeDialog(dlg) }, icon('close', 18)),
      ),
      h('div', { class: 'vault-search-wrap' }, icon('search', 17), searchInput),
      chips,
      listHost,
    ));
  }

  return {
    open() { openDialog(dlg); load(); },
  };
}

// ================================================================ Screen 7: Send to Phone (QR)
export function createQr(dlg, actions) {
  let mode = 'show'; // show | scan | synced
  let handoff = null;
  let camStream = null;
  let syncedDump = null;

  function stopCam() {
    if (camStream) { camStream.getTracks().forEach((t) => t.stop()); camStream = null; }
  }

  wireDialog(dlg, { onClose: stopCam });

  async function loadHandoff() {
    handoff = null;
    render();
    try {
      if (state.dump) {
        handoff = await api.handoff(state.dump.id);
      } else {
        const url = window.location.origin + '/';
        const svg = await api.qrSvg(url);
        handoff = { url, svg, bytes: url.length };
      }
    } catch (err) {
      errorToast(err);
    }
    render();
  }

  async function importPayload(raw) {
    const val = (raw || '').trim();
    if (!val) return;
    // Accept full local URL (#h=...), #h=..., raw JSON backup, or compressed token.
    let payload = val;
    if (val.startsWith('{')) {
      try {
        const obj = JSON.parse(val);
        if (obj.transcript) {
          setStream('saving');
          const created = await api.createDump(obj.transcript, obj.title);
          await actions.applyDump(created, { goWorkspace: false });
          syncedDump = created;
          mode = 'synced';
          stopCam();
          render();
          return;
        }
      } catch { setStream('idle'); /* fall through */ }
    }
    const idx = val.indexOf('#h=');
    if (idx !== -1) payload = val.slice(idx);
    setStream('saving');
    try {
      syncedDump = await api.importHandoff(payload);
      // Render the imported desk straight away so the readiness signal completes.
      await actions.applyDump(syncedDump, { goWorkspace: false });
      mode = 'synced';
      stopCam();
      render();
    } catch (err) {
      setStream('idle');
      errorToast(err);
    }
  }

  async function startCamera(videoEl, statusEl) {
    stopCam();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      statusEl.textContent = 'Camera unavailable in this browser — import a JSON backup or paste the code below.';
      return;
    }
    try {
      camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      videoEl.srcObject = camStream;
      await videoEl.play();
      statusEl.textContent = 'Point your camera at a TrailMind QR code, or import a JSON backup below.';
      if ('BarcodeDetector' in window) {
        const det = new window.BarcodeDetector({ formats: ['qr_code'] });
        const tick = async () => {
          if (!camStream || mode !== 'scan') return;
          try {
            const codes = await det.detect(videoEl);
            if (codes.length && codes[0].rawValue) { await importPayload(codes[0].rawValue); return; }
          } catch { /* ignore frame */ }
          if (!reducedMotion()) requestAnimationFrame(tick);
          else setTimeout(tick, 500);
        };
        tick();
      }
    } catch {
      statusEl.textContent = 'Camera permission not granted — use Import JSON Backup or paste the code below.';
    }
  }

  function render() {
    clear(dlg);
    const head = h('div', { class: 'modal-head' },
      h('h2', { id: 'qr-title', text: 'Send to Phone' }),
      h('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close Send to Phone', onclick: () => closeDialog(dlg) }, icon('close', 18)),
    );

    if (mode === 'synced') {
      dlg.appendChild(h('div', { class: 'modal-body qr-synced' },
        head,
        mascot(look({ state: 'waving', size: 170, label: 'Trail buddy waving' })),
        h('h3', { class: 'qr-sync-title', text: 'Synced. Your desk is here.' }),
        h('p', { class: 'muted-sm', text: 'Transferred straight over local room handoff — zero cloud.' }),
        h('button', {
          type: 'button', class: 'pill pill-dark pill-lg',
          onclick: async () => {
            const d = syncedDump;
            closeDialog(dlg);
            if (d) await actions.applyDump(d);
          },
        }, 'Open Synced Desk'),
      ));
      return;
    }

    const seg = h('div', { class: 'seg', role: 'tablist', 'aria-label': 'Handoff mode' },
      h('button', {
        type: 'button', role: 'tab', class: `seg-btn${mode === 'show' ? ' is-active' : ''}`, 'aria-selected': String(mode === 'show'),
        onclick: () => { stopCam(); mode = 'show'; render(); },
      }, 'Show QR'),
      h('button', {
        type: 'button', role: 'tab', class: `seg-btn${mode === 'scan' ? ' is-active' : ''}`, 'aria-selected': String(mode === 'scan'),
        onclick: () => { mode = 'scan'; render(); },
      }, 'Scan QR'),
    );

    const content = h('div', { class: 'qr-pane' });

    if (mode === 'show') {
      const box = h('div', { class: 'qr-frame', 'data-testid': 'qr-svg' });
      if (handoff && handoff.svg) {
        const svgEl = parseSvgString(handoff.svg);
        if (svgEl) {
          svgEl.setAttribute('class', 'qr-svg-el');
          box.appendChild(svgEl);
        }
        box.appendChild(h('span', { class: 'qr-center-badge', 'aria-hidden': 'true' },
          mascot(look({ state: 'idle', size: 42, face: true, decorative: true })),
        ));
      } else {
        box.appendChild(h('p', { class: 'muted-sm', text: 'Preparing offline QR…' }));
      }
      content.append(
        box,
        h('p', { class: 'qr-pill-note', text: `Compressed Offline Payload · Zero Cloud${handoff ? ` (${handoff.bytes} B)` : ''}` }),
        h('p', { class: 'muted-sm qr-desc', text: 'Open TrailMind on your phone and scan. Nothing leaves this room.' }),
        h('div', { class: 'qr-actions' },
          h('button', {
            type: 'button', class: 'pill pill-dark',
            onclick: () => {
              const payload = state.dump
                ? { version: 1, title: state.dump.title, transcript: state.dump.transcript, created_at: state.dump.created_at, tasks: state.dump.tasks }
                : { version: 1, note: 'TrailMind backup' };
              download(`trailmind-backup-${state.dump ? state.dump.id : 'desk'}.json`, JSON.stringify(payload, null, 2));
              toast('JSON backup downloaded.', { tone: 'ok' });
            },
          }, icon('download', 16), 'Download JSON Backup'),
          handoff && (handoff.payload || handoff.url)
            ? h('button', {
                type: 'button', class: 'pill pill-white',
                onclick: async () => {
                  const ok = await copyText(handoff.payload || handoff.url);
                  toast(ok ? 'Offline handoff code copied.' : 'Could not copy code.', { tone: ok ? 'ok' : 'info' });
                },
              }, icon('copy', 16), 'Copy Code')
            : null,
        ),
      );
    } else {
      const video = h('video', { class: 'qr-video', playsinline: true, muted: true });
      const status = h('p', { class: 'qr-cam-status', text: 'Starting camera viewfinder…' });
      const viewfinder = h('div', {
        class: 'qr-viewfinder',
        ondragover: (e) => { e.preventDefault(); e.currentTarget.classList.add('is-drop'); },
        ondragleave: (e) => { e.currentTarget.classList.remove('is-drop'); },
        ondrop: async (e) => {
          e.preventDefault();
          e.currentTarget.classList.remove('is-drop');
          const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
          if (f) await importPayload(await f.text());
        },
      },
        video,
        h('div', { class: 'qr-reticle', 'aria-hidden': 'true' }),
        status,
      );
      const fileInput = h('input', {
        type: 'file', accept: 'application/json,.json', class: 'sr-only', id: 'qr-file-input',
        onchange: async (e) => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          await importPayload(await f.text());
        },
      });
      const pasteInput = h('input', {
        type: 'text', class: 'qr-paste', placeholder: 'Or paste a #h= handoff code / link…',
        'aria-label': 'Paste handoff code',
      });
      const pasteForm = h('form', { class: 'qr-paste-form', onsubmit: (e) => { e.preventDefault(); importPayload(pasteInput.value); } },
        pasteInput,
        h('button', { type: 'submit', class: 'pill pill-dark pill-sm' }, 'Import'),
      );
      content.append(
        viewfinder,
        h('div', { class: 'qr-import-row' },
          fileInput,
          h('label', { for: 'qr-file-input', class: 'pill pill-white', role: 'button', tabindex: '0', onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); } } },
            icon('upload', 16), 'Import JSON Backup',
          ),
        ),
        pasteForm,
      );
      setTimeout(() => startCamera(video, status), 60);
    }

    dlg.appendChild(h('div', { class: 'modal-body qr-body' }, head, seg, content));
  }

  return {
    open() {
      mode = 'show';
      syncedDump = null;
      openDialog(dlg);
      loadHandoff();
    },
  };
}

// ================================================================ Live Off-Grid Privacy Proof
export function createProof(dlg, actions) {
  wireDialog(dlg);
  let renderSeq = 0;

  async function render() {
    const seq = ++renderSeq;
    const entries = (typeof performance !== 'undefined' && performance.getEntriesByType)
      ? performance.getEntriesByType('resource')
      : [];
    const ext = entries.filter((e) => {
      try { return new URL(e.name, window.location.href).origin !== window.location.origin; } catch { return false; }
    });
    const hosts = new Set();
    for (const e of ext) { try { hosts.add(new URL(e.name).host); } catch { /* ignore */ } }
    // transferSize is 0 for cached or cross-origin opaque entries, so this is a lower bound measured by the browser.
    const extBytes = ext.reduce((sum, e) => sum + (Number(e.transferSize) || 0), 0);
    const fmtBytes = (b) => (b >= 1024 ? `${(b / 1024).toFixed(1)} KB` : `${b} B`);
    const hostCount = hosts.size;
    const online = typeof navigator !== 'undefined' ? navigator.onLine : true;
    const swActive = typeof navigator !== 'undefined' && !!(navigator.serviceWorker && navigator.serviceWorker.controller);

    let sttInfo = null;
    try { sttInfo = await api.sttStatus(); } catch { sttInfo = null; }
    if (seq !== renderSeq || !dlg.open) return;
    clear(dlg);
    const dbKb = sttInfo && sttInfo.db_bytes ? ` (${Math.max(1, Math.round(sttInfo.db_bytes / 1024))} KB)` : '';
    let engineLabel = 'Browser local fallback';
    if (sttInfo && sttInfo.available) {
      const live = sttInfo.model || 'base model';
      const final = sttInfo.final_model_available && sttInfo.final_model ? sttInfo.final_model : live;
      engineLabel = final === live
        ? `faster-whisper · ${live} (live + final, CPU, offline)`
        : `faster-whisper · live ${live} · final ${final} (CPU, offline)`;
    }
    const hostLabel = `${hostCount} ${hostCount === 1 ? 'host' : 'hosts'} · ${fmtBytes(extBytes)}`;
    const netLabel = online
      ? `Online (${fmtBytes(extBytes)} transferred with ${hostCount} external ${hostCount === 1 ? 'host' : 'hosts'})`
      : '✈ Airplane Mode — 100% Local';

    const row = (label, value, ok = true) => h('div', { class: 'proof-row' },
      h('dt', { text: label }),
      h('dd', { class: ok ? 'is-ok' : '', text: value }),
    );

    dlg.appendChild(h('div', { class: 'modal-body proof-body' },
      h('div', { class: 'modal-head' },
        h('h2', { id: 'proof-title', text: 'Off-Grid Privacy Proof' }),
        h('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close privacy proof', onclick: () => closeDialog(dlg) }, icon('close', 18)),
      ),
      h('p', { class: 'muted-sm', text: online
        ? 'Live audit from this browser tab. Turn the network off and everything keeps working.'
        : 'Live audit from this browser tab. You are offline and everything still works.' }),
      h('dl', { class: 'proof-list' },
        row('External hosts contacted', hostLabel, hostCount === 0),
        row('Network status', netLabel, hostCount === 0),
        row('On-device speech AI', engineLabel, !!(sttInfo && sttInfo.available)),
        row('Local vault storage', `SQLite on disk${dbKb}`, true),
        row('Offline PWA shell', swActive ? 'Cached for zero-signal reload' : 'Ready to cache on reload', swActive),
      ),
      h('div', { class: 'modal-actions proof-actions' },
        actions.replayOnboarding
          ? h('button', { type: 'button', class: 'pill pill-ghost pill-sm', onclick: () => { closeDialog(dlg); actions.replayOnboarding(); } }, 'Replay Welcome')
          : null,
        h('button', { type: 'button', class: 'pill pill-dark', onclick: () => closeDialog(dlg) }, '✓ Verified Off-Grid'),
      ),
    ));
  }

  return {
    open() { openDialog(dlg); render(); },
  };
}

// ================================================================ Teach TrailMind (Voice Context)
export function createTeach(dlg) {
  const QUESTIONS = [
    {
      kind: 'topic',
      q: 'What are you studying, building, or working on right now?',
      placeholder: 'e.g. Computer Science dissertation, HackSheffield, TrailMind…',
    },
    {
      kind: 'people',
      q: 'Who do you talk to or email most—like supervisors, lecturers, or teammates?',
      placeholder: 'e.g. Dr Patel, Prof Smith, Maya, Sam…',
    },
    {
      kind: 'terms',
      q: 'Any module codes, project names, or tricky words I should learn?',
      placeholder: 'e.g. COMP301, ACS204, ShefESH, faster-whisper…',
    },
  ];

  let step = 0;
  let muted = false;
  let listening = false;
  let saving = false;
  let draft = '';
  let rec = null;
  let vocab = [];

  function stopRec() {
    listening = false;
    if (rec) {
      const r = rec;
      rec = null;
      try { r.stop(); } catch { /* ignore */ }
    }
  }

  wireDialog(dlg, {
    onClose: () => {
      stopSpeaking();
      stopRec();
    },
  });

  function speakCurrent() {
    if (muted || !dlg.open) return;
    const item = QUESTIONS[step];
    if (item) speak(item.q);
  }

  function renderChips(chipsHost) {
    clear(chipsHost);
    if (vocab.length) {
      for (const item of vocab) {
        const w = typeof item === 'string' ? item : item.word;
        if (!w) continue;
        chipsHost.appendChild(h('span', { class: 'teach-chip' },
          h('span', { text: w }),
          h('button', {
            type: 'button',
            class: 'teach-chip-del',
            'aria-label': `Remove "${w}"`,
            title: `Remove "${w}"`,
            onclick: async () => {
              try {
                await api.deleteSttVocab(w);
                vocab = vocab.filter((x) => (typeof x === 'string' ? x : x.word) !== w);
                renderChips(chipsHost);
              } catch (err) { errorToast(err); }
            },
          }, '×'),
        ));
      }
    } else {
      chipsHost.appendChild(h('p', { class: 'muted-sm', text: 'No custom words yet. Answer above or add one below.' }));
    }
  }

  async function loadVocab() {
    try {
      const res = await api.sttVocab();
      vocab = Array.isArray(res && res.words) ? res.words : [];
    } catch {
      vocab = [];
    }
    const chipsHost = $('.teach-chips', dlg);
    if (dlg.open && chipsHost) renderChips(chipsHost);
    else if (dlg.open) render();
  }

  function startSpeak() {
    if (listening) {
      stopRec();
      render();
      return;
    }
    if (!voiceSupport().stt) {
      toast('Microphone unavailable here — type your answer below.', { tone: 'info' });
      return;
    }
    stopSpeaking();
    listening = true;
    render();
    const priorText = draft.trim();
    rec = createRecognizer({
      continuous: false,
      priorText,
      onInterim: (t) => {
        if (!t || !dlg.open) return;
        const box = $('.teach-input', dlg);
        if (box && t !== 'Hearing you…' && t !== 'Transcribing locally…') {
          box.value = priorText ? `${priorText} ${t}` : t;
        }
      },
      onFinal: (t) => {
        if (!t) return;
        draft = priorText ? `${priorText} ${t}` : t;
        const box = $('.teach-input', dlg);
        if (box) box.value = draft;
      },
      onReplace: (full) => {
        if (!full) return;
        draft = priorText ? `${priorText} ${full}` : full;
        const box = $('.teach-input', dlg);
        if (box) box.value = draft;
      },
      onEnd: () => {
        listening = false;
        rec = null;
        if (dlg.open) render();
      },
      onError: (_code, msg) => {
        listening = false;
        rec = null;
        if (msg) toast(msg, { tone: 'info' });
        if (dlg.open) render();
      },
    });
    if (rec) rec.start();
  }

  async function saveAndNext() {
    if (saving) return;
    stopRec();
    stopSpeaking();
    const cur = QUESTIONS[step];
    const text = draft.trim();
    if (text) {
      saving = true;
      render();
      try {
        const res = await api.learnSttContext(text, cur.kind);
        if (Array.isArray(res && res.vocab)) vocab = res.vocab;
        else await loadVocab();
        const added = Array.isArray(res && res.added) ? res.added : [];
        if (added.length) {
          toast(`Learned ${added.length} ${added.length === 1 ? 'word' : 'words'} locally.`, { tone: 'ok' });
        } else {
          toast('Saved to your local context.', { tone: 'ok' });
        }
        announce('Voice context updated locally.');
      } catch (err) {
        errorToast(err);
      } finally {
        saving = false;
      }
    }
    draft = '';
    if (step < QUESTIONS.length - 1) {
      step += 1;
      render();
      speakCurrent();
    } else {
      render();
    }
  }

  function render() {
    clear(dlg);
    const cur = QUESTIONS[step] || QUESTIONS[0];

    const muteBtn = h('button', {
      type: 'button',
      class: `pill pill-ghost pill-xs${muted ? '' : ' is-active'}`,
      'aria-pressed': String(muted),
      onclick: () => {
        muted = !muted;
        if (muted) stopSpeaking();
        else speakCurrent();
        render();
      },
    }, muted ? '🔇 Muted' : '🔊 Voice On');

    const head = h('div', { class: 'modal-head' },
      h('div', null,
        h('h2', { id: 'teach-title', text: 'Teach TrailMind' }),
        h('p', { class: 'muted-sm', text: 'On-device voice dictionary · 0 KB sent' }),
      ),
      h('div', { class: 'teach-head-tools' },
        muteBtn,
        h('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Close Teach TrailMind', onclick: () => closeDialog(dlg) }, icon('close', 18)),
      ),
    );

    const stepRow = h('div', { class: 'teach-steps', role: 'tablist', 'aria-label': 'Personalisation questions' },
      ...QUESTIONS.map((q, idx) =>
        h('button', {
          type: 'button',
          role: 'tab',
          class: `chip${idx === step ? ' is-active' : ''}`,
          'aria-selected': String(idx === step),
          onclick: () => {
            stopRec();
            stopSpeaking();
            step = idx;
            draft = '';
            render();
            speakCurrent();
          },
        }, `${idx + 1}. ${q.kind === 'topic' ? 'Focus' : q.kind === 'people' ? 'People' : 'Terms'}`),
      ),
    );

    const input = h('textarea', {
      class: 'teach-input',
      rows: 2,
      maxlength: 600,
      placeholder: cur.placeholder,
      'aria-label': cur.q,
      oninput: (e) => { draft = e.target.value; },
    });
    input.value = draft;

    const speakBtn = h('button', {
      type: 'button',
      class: `pill pill-sm ${listening ? 'pill-dark' : 'pill-white'}`,
      'aria-pressed': String(listening),
      onclick: startSpeak,
    }, icon(listening ? 'micOff' : 'mic', 15), listening ? 'Stop Mic' : 'Speak');

    const saveBtn = h('button', {
      type: 'button',
      class: 'pill pill-dark pill-sm',
      disabled: saving,
      onclick: saveAndNext,
    }, saving ? 'Saving…' : (step < QUESTIONS.length - 1 ? 'Save & Next →' : 'Save'));

    const promptCard = h('div', { class: 'teach-card' },
      h('div', { class: 'teach-mascot' },
        mascot(look({ state: listening ? 'listening' : 'waving', size: 84, decorative: true })),
      ),
      h('p', { class: 'teach-kicker', text: `Question ${step + 1} of ${QUESTIONS.length}` }),
      h('h3', { class: 'teach-q', text: cur.q }),
      input,
      h('div', { class: 'teach-controls' },
        speakBtn,
        saveBtn,
      ),
    );

    const manualInput = h('input', {
      type: 'text',
      class: 'teach-add-input',
      placeholder: 'Add a name or module code…',
      'aria-label': 'Add a custom word to local voice dictionary',
      maxlength: 80,
    });
    const addForm = h('form', {
      class: 'teach-add-form',
      onsubmit: async (e) => {
        e.preventDefault();
        const val = manualInput.value.trim();
        if (!val) return;
        manualInput.value = '';
        try {
          const res = await api.learnSttContext(val, 'terms');
          if (Array.isArray(res && res.vocab)) vocab = res.vocab;
          else await loadVocab();
          toast('Added to local dictionary.', { tone: 'ok' });
          render();
        } catch (err) { errorToast(err); }
      },
    },
      manualInput,
      h('button', { type: 'submit', class: 'pill pill-white pill-xs' }, '+ Add'),
    );

    const chipsHost = h('div', { class: 'teach-chips', 'aria-live': 'polite' });
    renderChips(chipsHost);

    const vocabBox = h('div', { class: 'teach-vocab' },
      h('h4', { class: 'teach-vocab-title', text: "Words I've Learned About You" }),
      chipsHost,
      addForm,
    );

    dlg.appendChild(h('div', { class: 'modal-body teach-body' }, head, stepRow, promptCard, vocabBox));
  }

  return {
    open() {
      step = 0;
      draft = '';
      listening = false;
      openDialog(dlg);
      render();
      loadVocab();
      speakCurrent();
    },
  };
}
