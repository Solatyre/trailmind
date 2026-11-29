// TrailMind main controller: wires all 7 calm screens to the local FastAPI backend.
import { h, s, $, $all, clear, sleep, reducedMotion } from './dom.js';
import { api, isMissingRoute, demoNowHeaders } from './api.js';
import { state, setState, prefs, look } from './store.js';
import { createMascot, COLORS, displayName } from './companion.js';
import { icon } from './icons.js';
import { createMindmap } from './mindmap.js';
import { renderMapChrome, renderTasksCard, renderCalendarCard, renderDraftCard } from './views.js';
import { createDestress, createWardrobe, createWalk, createVault, createQr, createProof, createTeach } from './modals.js';
import { createRecognizer, voiceSupport } from './voice.js';
import { showScreen, openDialog, closeDialog, wireDialog, toast, errorToast, unlockBanner, announce, setStream, correctionsNote } from './ui.js';

let homeMascot = null;
let obAMascot = null;
let obBMascot = null;
let mindmap = null;
let modals = {};
let demos = [];
let editingNode = null;
let captureMode = 'babble'; // 'babble' | 'vent'

// Recording / demo session state
let session = null; // { mode: 'mic'|'demo', paused, aborted, text, title, rec, ghosts }

// 6 calm anchor positions around the mascot (% in stage) for drifting ghost bubbles.
const GHOST_SLOTS = [
  { x: 18, y: 24 },
  { x: 82, y: 22 },
  { x: 14, y: 54 },
  { x: 86, y: 52 },
  { x: 22, y: 78 },
  { x: 78, y: 76 },
];

const DEMO_GHOSTS = {
  'peak-district': ['Call Sarah 2pm', 'Dentist 2pm?', 'Email landlord', 'Text Maya · tent', 'Trail report Fri/Thu', 'Pack boots & GPS'],
  'thesis-sprint': ['Literature review', 'Email Dr Patel', 'Library Tue 10am', 'Survey analysis', 'Slides Fri/Wed?', 'Printer ink'],
  'founder-commute': ['Standup 10am', 'Investor call 10:30', 'Updated deck', 'Onboarding bug', 'Train Thursday', 'Reply to Tom'],
};

// ---------------------------------------------------------------- companion & mascot sync
function refreshRewardPill() {
  const pill = $('#reward-pill');
  if (!pill) return;
  const comp = state.companion;
  if (!comp) { pill.textContent = '0/3 brain dumps until next outfit unlock'; return; }
  const dumps = comp.dumps || 0;
  // Find the nearest locked item in wardrobe or fall back to next_unlock_in.
  let nextAt = null;
  if (comp.wardrobe) {
    const all = [...(comp.wardrobe.hats || []), ...(comp.wardrobe.bags || []), ...(comp.wardrobe.glasses || [])];
    const locked = all.filter((x) => !x.unlocked && x.unlock_at_dumps > dumps).sort((a, b) => a.unlock_at_dumps - b.unlock_at_dumps);
    if (locked.length) nextAt = locked[0].unlock_at_dumps;
  }
  if (nextAt) {
    pill.textContent = `${dumps}/${nextAt} brain dumps until next outfit unlock`;
  } else {
    const step = 3;
    const prog = dumps % step;
    pill.textContent = `${prog}/${step} brain dumps until next outfit unlock`;
  }
}

function refreshMascots() {
  const l = look();
  if (homeMascot) homeMascot.update(l);
  if (obAMascot) obAMascot.update({ ...l, state: 'snoozing' });
  if (obBMascot) obBMascot.update({ ...l, state: 'waving' });
  if (state.dump && mindmap) renderMapChrome(mindmap, actions);
  refreshRewardPill();
}

async function loadCompanion() {
  try {
    const comp = await api.companion();
    setState({ companion: comp });
    if (comp.color || comp.fur_color) prefs.color = comp.color || comp.fur_color;
    refreshMascots();
  } catch { /* offline fallback handled gracefully */ }
}

// ---------------------------------------------------------------- dump lifecycle
async function applyDump(dump, { goWorkspace = true, confirmSpeech = false } = {}) {
  state.dismissedGaps.clear();
  state.confirmSpeechDumpId = confirmSpeech && dump ? dump.id : null;
  setState({ dump });
  try {
    const sched = await api.schedule(dump.id);
    setState({ schedule: sched });
  } catch {
    setState({ schedule: { blocks: [], conflicts: 0 } });
  }
  if (goWorkspace) showScreen('workspace');
  renderWorkspace();
  // Check newly unlocked rewards from dump creation.
  const unlocked = dump.companion && dump.companion.unlocked_now;
  await loadCompanion();
  if (unlocked && unlocked.length) {
    const first = unlocked[0];
    unlockBanner(displayName(first), () => modals.wardrobe.open());
  }
  if (dump && dump.mode === 'vent') {
    const valMsg = dump.validation || 'That sounds like a lot to carry right now.';
    toast(valMsg, { tone: 'info', timeout: 6000 });
    if (modals.destress) modals.destress.open(null, { ventSingleStep: true });
  }
  // Readiness signal: only after the save resolved and every workspace view has rendered.
  setStream('saved');
}

async function refreshDump() {
  if (!state.dump) return;
  try {
    const fresh = await api.getDump(state.dump.id);
    const sched = await api.schedule(state.dump.id);
    setState({ dump: fresh, schedule: sched });
    renderWorkspace();
    modals.destress.refresh();
  } catch (err) {
    errorToast(err);
  }
}

async function openDump(id) {
  try {
    const d = await api.getDump(id);
    await applyDump(d);
  } catch (err) {
    errorToast(err);
  }
}

async function saveTranscript(transcript, title = null, voiceStress = null, headers = undefined, { confirmSpeech = false, mode = undefined } = {}) {
  const clean = (transcript || '').trim();
  if (!clean) {
    toast('Say or write a quick thought first.', { tone: 'info' });
    return;
  }
  setStream('saving');
  try {
    const dump = await api.createDump(clean, title, voiceStress, headers, mode);
    await applyDump(dump, { confirmSpeech });
  } catch (err) {
    setStream('idle');
    errorToast(err);
  }
}

function renderWorkspace() {
  const dump = state.dump;
  if (!dump) return;
  const extra = state.localNodes[dump.id] || [];
  mindmap.render(dump, extra);
  renderMapChrome(mindmap, actions);
  renderTasksCard(actions);
  renderCalendarCard(actions);
  renderDraftCard();
}

const actions = {
  applyDump,
  refreshDump,
  openDump,
  saveTranscript,
  refreshMascots,
  openDestress: (taskId = null, opts = {}) => modals.destress && modals.destress.open(taskId, opts),
  replayOnboarding: () => runOnboarding(),
  goHome() { showScreen('home'); resetCaptureUi(); },
  openAddNode() {
    const input = $('#addnode-text');
    if (input) input.value = '';
    openDialog($('#dlg-addnode'), input);
  },
  openEditNode(node) {
    if (!node || !node.taskId) return;
    editingNode = { id: node.id, taskId: node.taskId, prevText: node.full || node.label || '' };
    const input = $('#editnode-text');
    if (input) {
      input.value = editingNode.prevText;
      input.select();
    }
    openDialog($('#dlg-editnode'), input);
  },
};

// ---------------------------------------------------------------- Screen 1: Onboarding
function wireOnboarding() {
  obAMascot = createMascot($('#ob-a-mascot'), look({ state: 'snoozing', size: 196, label: 'Trail buddy snoozing' }));
  obBMascot = createMascot($('#ob-b-mascot'), look({ state: 'waving', size: 204, label: 'Trail buddy waving hello' }));

  const swHost = $('#ob-swatches');
  const starter = COLORS.slice(0, 3); // Sand, Sage, Peach
  const renderSwatches = () => {
    clear(swHost);
    for (const c of starter) {
      const checked = prefs.color === c.id;
      swHost.appendChild(h('button', {
        type: 'button',
        role: 'radio',
        class: `swatch${checked ? ' is-selected' : ''}`,
        'aria-checked': String(checked),
        'aria-label': c.name,
        title: c.name,
        onclick: async () => {
          prefs.color = c.id;
          obBMascot.update(look({ state: 'waving', color: c.id }));
          obAMascot.update(look({ state: 'snoozing', color: c.id }));
          renderSwatches();
          try {
            const comp = await api.equip('color', c.id, c.id);
            setState({ companion: comp });
          } catch { /* local prefs already saved */ }
        },
      }, h('span', { class: 'swatch-dot', style: `background:${c.fill}` }), h('span', { class: 'swatch-name', text: c.name })));
    }
  };
  renderSwatches();

  $('#ob-open').addEventListener('click', () => {
    prefs.onboarded = true;
    refreshMascots();
    showScreen('home');
  });
}

async function runOnboarding() {
  showScreen('onboard', { focus: false });
  const stepA = $('#ob-a');
  const stepB = $('#ob-b');
  const bar = $('#ob-progress');
  const fill = $('#ob-progress-fill');
  stepA.hidden = false;
  stepB.hidden = true;
  fill.style.width = '0%';

  if (reducedMotion()) {
    fill.style.width = '100%';
    bar.setAttribute('aria-valuenow', '100');
    await sleep(180);
  } else {
    const steps = [18, 42, 68, 92, 100];
    for (const v of steps) {
      fill.style.width = `${v}%`;
      bar.setAttribute('aria-valuenow', String(v));
      await sleep(180);
    }
    await sleep(120);
  }
  stepA.hidden = true;
  stepB.hidden = false;
  $('#ob-title').focus({ preventScroll: true });
}

// ---------------------------------------------------------------- Screen 2: Capture Home & Ghost Bubbles
function clearGhosts() {
  clear($('#ghosts'));
  clear($('#ghost-lines'));
}

function addGhost(label, index) {
  const slot = GHOST_SLOTS[index % GHOST_SLOTS.length];
  const ghosts = $('#ghosts');
  const lines = $('#ghost-lines');
  if (!ghosts || !lines) return;

  const bubble = h('span', {
    class: 'ghost-bubble',
    style: `left:${slot.x}%;top:${slot.y}%`,
    text: label,
  });
  ghosts.appendChild(bubble);
  requestAnimationFrame(() => bubble.classList.add('is-in'));

  // Curved dashed SVG path from center (50, 48) to slot
  const cx = (50 + slot.x) / 2;
  const cy = (48 + slot.y) / 2 - (slot.y < 50 ? 8 : -8);
  const path = s('path', {
    d: `M 50 48 Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${slot.x} ${slot.y}`,
    class: 'ghost-line',
  });
  lines.appendChild(path);
}

function resetCaptureUi({ keepStream = false } = {}) {
  if (session) {
    session.aborted = true;
    if (session.rec) session.rec.stop();
    session = null;
  }
  if (!keepStream) setStream('idle');
  homeMascot.setState('idle');
  $('#home-title').textContent = 'Ready when you are';
  $('#home-sub').textContent = "Tap the mic and ramble — lectures, errands, or thoughts. I'll quietly sort it into a plan.";
  $('#home-caption').textContent = '';
  $('#demo-badge').hidden = true;
  $('#stage-controls').hidden = true;
  $('#btn-stopdemo').hidden = true;
  if ($('#btn-cancel')) $('#btn-cancel').hidden = true;
  $('#netlog').hidden = true;
  if ($('#ghosts')) $('#ghosts').hidden = false;
  if ($('#ghost-lines')) $('#ghost-lines').hidden = false;
  const mic = $('#btn-mic');
  mic.setAttribute('aria-pressed', 'false');
  mic.setAttribute('aria-label', 'Start Brain Dump');
  mic.classList.remove('is-recording', 'is-paused');
  clear(mic);
  mic.appendChild(icon('mic', 30));
  clearGhosts();
}

function setRecordingUi({ isDemo, paused = false, isVent = false }) {
  const mic = $('#btn-mic');
  mic.setAttribute('aria-pressed', 'true');
  mic.setAttribute('aria-label', paused ? 'Resume Mic' : 'Pause Mic');
  mic.classList.toggle('is-recording', !paused);
  mic.classList.toggle('is-paused', paused);
  clear(mic);
  mic.appendChild(icon(paused ? 'play' : 'pause', 26));

  $('#demo-badge').hidden = !isDemo;
  $('#stage-controls').hidden = false;
  $('#btn-pause').hidden = true;
  const stopBtn = $('#btn-stopdemo');
  stopBtn.hidden = false;
  stopBtn.textContent = isDemo ? '✕ Stop Demo' : '■ Stop & Sort';
  const cancelBtn = $('#btn-cancel');
  if (cancelBtn) cancelBtn.hidden = isDemo;
  $('#netlog').hidden = !isDemo;

  if (paused) {
    homeMascot.setState('paused');
    $('#home-title').textContent = 'Paused — take your time';
    $('#home-sub').textContent = 'Resume whenever you want, or stop to structure what you have.';
  } else if (isVent) {
    homeMascot.setState('destress');
    $('#home-title').textContent = 'Listening quietly…';
    $('#home-sub').textContent = 'Let it out. No tasks or pressure right now.';
  } else {
    homeMascot.setState('listening');
    $('#home-title').textContent = 'Listening… keep rambling';
    $('#home-sub').textContent = isDemo ? 'Playing local sample voice — zero bytes sent.' : 'Speak naturally. Pause or stop whenever you like.';
  }
}

async function runDemo(key) {
  showScreen('home');
  resetCaptureUi();
  const demo = demos.find((d) => d.key === key) || demos[0];
  if (!demo) return;
  prefs.demo = demo.key;
  highlightDemoStrip();

  const cur = { mode: 'demo', paused: false, aborted: false, text: '', title: demo.title, ghosts: 0 };
  session = cur;
  setStream('streaming');
  setRecordingUi({ isDemo: true, paused: false });

  const phrases = demo.transcript.split(/(?<=[.!?])\s+/).filter(Boolean);
  const ghostList = DEMO_GHOSTS[demo.key] || ['Email Sam', 'Friday sync?', 'Groceries', 'Thesis outline'];
  const cap = $('#home-caption');
  const fast = reducedMotion();

  for (let i = 0; i < phrases.length; i++) {
    while (cur.paused && !cur.aborted) await sleep(120);
    if (cur.aborted) return;
    const p = phrases[i];
    cur.text = (cur.text ? cur.text + ' ' : '') + p;
    cap.textContent = `“${p}”`;
    if (/\?/.test(p)) homeMascot.react('perk');
    else if (/\b(panic|panicking|overwhelm|behind|stressed|too much|urgent|forgot|clash)\b/i.test(p)) homeMascot.react('empathy');
    else homeMascot.react('nod');
    if (i < ghostList.length) {
      addGhost(ghostList[i], cur.ghosts++);
    }
    await sleep(fast ? 90 : 480);
  }

  if (cur.aborted) return;
  session = null;
  // Sample demos pin the parser clock to 08:00 today so '2pm' always means today.
  await saveTranscript(demo.transcript, demo.title, null, demoNowHeaders());
  resetCaptureUi({ keepStream: true });
}

function startMic() {
  resetCaptureUi();
  const isVent = captureMode === 'vent';
  const cur = { mode: 'mic', captureMode, paused: false, aborted: false, stopping: false, text: '', title: null, rec: null, ghosts: 0, peakVoiceStress: 0 };
  session = cur;
  setStream('streaming');
  setRecordingUi({ isDemo: false, paused: false, isVent });
  if (isVent) {
    if ($('#ghosts')) $('#ghosts').hidden = true;
    if ($('#ghost-lines')) $('#ghost-lines').hidden = true;
  }

  const cap = $('#home-caption');
  const extractGhost = (chunk) => {
    if (isVent) return;
    const words = String(chunk || '').trim().split(/\s+/).slice(0, 4).join(' ');
    if (words && cur.ghosts < 6) addGhost(words, cur.ghosts++);
  };
  let ghostSeq = 0;
  const syncGhosts = async (fallbackChunk) => {
    if (isVent) return;
    const text = cur.text.trim();
    if (!text) return;
    const seq = ++ghostSeq;
    try {
      const res = await api.previewText(text);
      if (seq !== ghostSeq || cur.aborted || session !== cur) return;
      const tasks = Array.isArray(res && res.tasks) ? res.tasks : [];
      clearGhosts();
      cur.ghosts = 0;
      for (const t of tasks.slice(0, 6)) {
        const raw = t && t.text ? String(t.text).trim() : '';
        if (!raw) continue;
        const lbl = raw.length > 34 ? `${raw.slice(0, 33).trimEnd()}…` : raw;
        addGhost(lbl, cur.ghosts++);
      }
    } catch {
      if (seq === ghostSeq && !cur.aborted && session === cur && fallbackChunk) {
        extractGhost(fallbackChunk);
      }
    }
  };

  if (voiceSupport().stt) {
    cap.textContent = 'Listening locally on this device…';
    // Text present before recording started is kept; the final pass only replaces this recording's draft.
    const priorText = cur.text.trim();
    correctionsNote([]);
    const rec = createRecognizer({
      continuous: true,
      autoStop: true,
      autoStopMs: 10000,
      priorText,
      dumpId: () => (state.dump ? state.dump.id : null),
      onLevels: (bars) => { if (!cur.paused) homeMascot.setLevels(bars); },
      onTone: ({ cue }) => { if (!cur.paused && !isVent && cue) homeMascot.react(cue); },
      onPauseThink: (thinking) => { if (thinking && !cur.paused && !isVent) homeMascot.react('think'); },
      onInterim: (t) => {
        if (cur.paused) return;
        if (t) cap.textContent = t === 'Hearing you…' || t === 'Transcribing locally…' ? t : `“${t}”`;
      },
      onFinal: (t, voiceStress) => {
        if (!t) return;
        cur.text = (cur.text ? cur.text + ' ' : '') + t;
        cap.textContent = `“${t}”`;
        syncGhosts(t);
        if (voiceStress && typeof voiceStress.score === 'number') {
          if (voiceStress.score > cur.peakVoiceStress) cur.peakVoiceStress = voiceStress.score;
          if (voiceStress.score >= 55) {
            homeMascot.react('empathy');
            $('#home-sub').textContent = `Voice sounds a bit rushed (${voiceStress.wpm ? `${voiceStress.wpm} wpm` : 'elevated pace'}) — I'll put urgent items first.`;
          } else if (/\?/.test(t)) {
            homeMascot.react('perk');
          } else {
            homeMascot.react('nod');
          }
        } else {
          homeMascot.react(/\?/.test(t) ? 'perk' : 'nod');
        }
      },
      onReplace: (fullText, voiceStress, meta) => {
        if (!fullText) return;
        cur.text = priorText ? `${priorText} ${fullText}` : fullText;
        cap.textContent = `“${fullText}”`;
        syncGhosts(fullText);
        if (voiceStress && typeof voiceStress.score === 'number' && voiceStress.score > cur.peakVoiceStress) {
          cur.peakVoiceStress = voiceStress.score;
        }
        if (meta && meta.corrections && meta.corrections.length) correctionsNote(meta.corrections);
      },
      onEnd: () => {
        if (!cur.stopping && !cur.aborted) stopActiveCapture();
      },
      onError: (code, msg) => {
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          toast('Microphone permission was blocked — allow mic access in your browser, or use Write Instead.', { tone: 'info' });
          resetCaptureUi();
        } else if (code === 'audio-capture') {
          toast('No microphone detected — check your Windows input device, or use Write Instead.', { tone: 'info' });
          resetCaptureUi();
        } else if (code === 'network') {
          toast('Browser cloud speech failed offline — restart TrailMind to use local Whisper, or Write Instead.', { tone: 'info' });
          resetCaptureUi();
        } else if (code === 'stt-unavailable' || code === 'mic-error') {
          toast(msg || 'Microphone could not start — check browser permissions or try Write Instead.', { tone: 'info' });
          resetCaptureUi();
        } else if (msg) {
          toast(msg, { tone: 'info' });
        }
      },
    });
    cur.rec = rec;
    if (rec) rec.start();
  } else {
    cap.textContent = 'Microphone access is unavailable here — tap Write Instead or try a Sample Voice.';
    addGhost('Email Sam', 0);
    addGhost('Friday sync?', 1);
  }
}

async function stopActiveCapture() {
  if (!session || session.stopping) return;
  const cur = session;
  cur.stopping = true;
  cur.aborted = true;
  const cap = $('#home-caption');
  if (cur.rec) {
    if (cur.mode === 'mic' && cap) cap.textContent = 'Finishing local transcription…';
    await cur.rec.stop();
  }
  const text = cur.text.trim();
  const title = cur.title;
  const voiceStress = cur.peakVoiceStress > 0 ? cur.peakVoiceStress : null;
  const curMode = cur.mode;
  const curCaptureMode = cur.captureMode || 'babble';
  session = null;
  resetCaptureUi();
  if (text) {
    await saveTranscript(text, title, voiceStress, undefined, { confirmSpeech: curMode === 'mic' && curCaptureMode !== 'vent', mode: curCaptureMode });
  } else {
    toast('Didn’t catch any speech — speak a little closer to your mic, or use Write Instead.', { tone: 'info' });
  }
}

async function cancelActiveCapture() {
  if (!session) return;
  const cur = session;
  cur.stopping = true;
  cur.aborted = true;
  session = null;
  if (cur.rec) {
    try { await cur.rec.stop(); } catch { /* ignore */ }
  }
  resetCaptureUi();
  toast('Recording cancelled.', { tone: 'info' });
}

function highlightDemoStrip() {
  for (const b of $all('.demo-chip')) {
    b.classList.toggle('is-active', b.dataset.key === prefs.demo);
  }
}

async function loadDemos() {
  try {
    demos = await api.demos();
  } catch {
    demos = [];
  }
  const strip = $('#demo-strip');
  if (!strip) return;
  for (const d of demos) {
    strip.appendChild(h('button', {
      type: 'button',
      class: 'chip demo-chip',
      'data-key': d.key,
      'data-testid': `demo-${d.key}`,
      onclick: () => runDemo(d.key),
    }, d.title));
  }
  highlightDemoStrip();
}

// ---------------------------------------------------------------- Workspace tabs & dialogs
function wireTabs() {
  const tabs = $all('#ws-tabs [role="tab"]');
  const grid = $('#ws-grid');
  function activate(tab) {
    grid.dataset.tab = tab.dataset.tab;
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
    }
    if (tab.dataset.tab === 'map' && mindmap) requestAnimationFrame(() => mindmap.fit());
  }
  tabs.forEach((t, idx) => {
    t.addEventListener('click', () => activate(t));
    t.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight') { e.preventDefault(); const n = tabs[(idx + 1) % tabs.length]; activate(n); n.focus(); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); const n = tabs[(idx - 1 + tabs.length) % tabs.length]; activate(n); n.focus(); }
    });
  });
}

function wireSimpleModals() {
  const dlgWrite = $('#dlg-write');
  wireDialog(dlgWrite);
  $('#btn-write').addEventListener('click', () => {
    $('#write-text').value = '';
    openDialog(dlgWrite, $('#write-text'));
  });
  $('#write-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = $('#write-text').value.trim();
    if (!text) return;
    closeDialog(dlgWrite);
    await saveTranscript(text);
  });

  const dlgNode = $('#dlg-addnode');
  wireDialog(dlgNode);
  $('#addnode-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const label = $('#addnode-text').value.trim();
    if (!label || !state.dump) return;
    closeDialog(dlgNode);
    try {
      const res = await api.addTask(state.dump.id, label);
      if (res && res.dump) {
        await applyDump(res.dump, { goWorkspace: false });
      } else {
        await refreshDump();
      }
      toast('Node added to your plan.', { tone: 'ok' });
    } catch (err) {
      if (isMissingRoute(err)) {
        const list = state.localNodes[state.dump.id] || [];
        list.push({ id: `local:${Date.now()}`, label });
        state.localNodes[state.dump.id] = list;
        renderWorkspace();
        toast('Node added to map.', { tone: 'ok' });
      } else {
        errorToast(err);
      }
    }
  });

  const dlgEdit = $('#dlg-editnode');
  if (dlgEdit) {
    wireDialog(dlgEdit, {
      onClose: () => {
        const targetId = editingNode && editingNode.id;
        editingNode = null;
        if (targetId) {
          const btn = $(`[data-node="${CSS.escape(targetId)}"]`);
          if (btn) btn.focus({ preventScroll: true });
        }
      },
    });
    $('#editnode-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const target = editingNode;
      if (!target) { closeDialog(dlgEdit); return; }
      const text = $('#editnode-text').value.trim();
      if (!text) { $('#editnode-text').focus(); return; }
      if (text === target.prevText.trim()) { closeDialog(dlgEdit); return; }
      closeDialog(dlgEdit);
      try {
        await api.patchTask(target.taskId, { text });
        await refreshDump();
        announce('Bubble updated. TrailMind learned your correction.');
        toast('Bubble updated — learned your wording.', { tone: 'ok' });
        const btn = $(`[data-node="${CSS.escape(target.id)}"]`);
        if (btn) btn.focus({ preventScroll: true });
      } catch (err) {
        errorToast(err);
      }
    });
  }
}

function wireTopbar() {
  // Populate icon-only buttons cleanly via icons.js
  $('#btn-vault').appendChild(icon('vault', 20));
  $('#btn-wardrobe').appendChild(icon('hanger', 20));
  $('#btn-dyslexia').appendChild(icon('spacing', 20));

  // Dyslexia spacing toggle
  const dysBtn = $('#btn-dyslexia');
  const syncDys = () => {
    document.body.classList.toggle('dyslexia', prefs.dyslexia);
    dysBtn.setAttribute('aria-pressed', String(prefs.dyslexia));
  };
  syncDys();
  dysBtn.addEventListener('click', () => {
    prefs.dyslexia = !prefs.dyslexia;
    syncDys();
    announce(prefs.dyslexia ? 'Dyslexia-friendly spacing on' : 'Dyslexia-friendly spacing off');
  });

  // Top bar actions
  $('#btn-demo').addEventListener('click', () => runDemo(prefs.demo || 'peak-district'));
  $('#btn-newdump').addEventListener('click', () => { showScreen('home'); resetCaptureUi(); });
  $('#btn-destress').addEventListener('click', () => modals.destress.open());
  $('#btn-wardrobe').addEventListener('click', () => modals.wardrobe.open());
  $('#btn-vault').addEventListener('click', () => modals.vault.open());
  $('#btn-qr').addEventListener('click', () => modals.qr.open());
  $('#btn-walk').addEventListener('click', () => modals.walk.open());
  $('#btn-teach')?.addEventListener('click', () => modals.teach.open());

  // Click Off-Grid pill for live zero-cloud privacy proof (dblclick replays onboarding)
  $('#offgrid-pill').addEventListener('click', () => modals.proof.open());
  $('#offgrid-pill').addEventListener('dblclick', () => { modals.proof && closeDialog($('#dlg-proof')); runOnboarding(); });

  function togglePauseCapture() {
    if (!session) return;
    session.paused = !session.paused;
    setRecordingUi({ isDemo: session.mode === 'demo', paused: session.paused, isVent: session.captureMode === 'vent' });
    if (session.rec) {
      if (session.paused && session.rec.pause) session.rec.pause();
      else if (!session.paused && session.rec.resume) session.rec.resume();
    }
  }

  // Vent vs Babble mode toggle
  const ventBtn = $('#btn-vent');
  if (ventBtn) {
    ventBtn.addEventListener('click', () => {
      captureMode = captureMode === 'vent' ? 'babble' : 'vent';
      const on = captureMode === 'vent';
      ventBtn.setAttribute('aria-pressed', String(on));
      ventBtn.classList.toggle('is-active', on);
      announce(on ? 'Just Need to Vent mode on' : 'Brain Dump mode on');
    });
  }

  // Capture home controls: center mic toggles Pause/Resume while active; side buttons Stop & Sort or Cancel.
  $('#btn-mic').addEventListener('click', () => {
    if (session) togglePauseCapture();
    else startMic();
  });
  $('#btn-pause').addEventListener('click', togglePauseCapture);
  $('#btn-stopdemo').addEventListener('click', () => stopActiveCapture());
  $('#btn-cancel')?.addEventListener('click', () => cancelActiveCapture());
}

// ---------------------------------------------------------------- boot
async function boot() {
  homeMascot = createMascot($('#home-mascot'), look({ state: 'idle', size: 204, label: 'Trail buddy ready to listen' }));
  const hmSlot = $('#home-mascot');
  hmSlot.classList.add('mascot-interactive');
  hmSlot.title = 'Click to change outfit';
  hmSlot.addEventListener('click', () => {
    if (session) return;
    homeMascot.react('bounce');
    setTimeout(() => modals.wardrobe.open('bags'), 180);
  });
  mindmap = createMindmap($('#mm-viewport'), {
    onSelect: (node) => {
      if (node.taskId) {
        const row = $(`[data-task="${node.taskId}"]`);
        if (row) row.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'nearest' });
      }
    },
    onEdit: (node) => actions.openEditNode(node),
  });

  modals = {
    destress: createDestress($('#dlg-destress'), actions),
    wardrobe: createWardrobe($('#dlg-wardrobe'), actions),
    walk: createWalk($('#dlg-walk'), actions),
    vault: createVault($('#dlg-vault'), actions),
    qr: createQr($('#dlg-qr'), actions),
    proof: createProof($('#dlg-proof'), actions),
    teach: createTeach($('#dlg-teach')),
  };

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('./sw.js').catch(() => {});
  }

  wireOnboarding();
  wireTopbar();
  wireTabs();
  wireSimpleModals();
  resetCaptureUi();

  await Promise.all([loadCompanion(), loadDemos()]);

  // Check incoming #h= handoff payload
  if (window.location.hash && window.location.hash.startsWith('#h=')) {
    const token = window.location.hash;
    history.replaceState(null, '', window.location.pathname);
    prefs.onboarded = true;
    setStream('saving');
    try {
      const dump = await api.importHandoff(token);
      await applyDump(dump);
      toast('Synced. Your desk is here.', { tone: 'ok' });
      return;
    } catch (err) {
      setStream('idle');
      errorToast(err, 'Could not import handoff link.');
    }
  }

  if (prefs.onboarded) {
    showScreen('home');
  } else {
    runOnboarding();
  }
}

document.addEventListener('DOMContentLoaded', boot);
