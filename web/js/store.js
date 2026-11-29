// Single source of truth so every screen stays in sync.
export const state = {
  dump: null,          // persisted Dump JSON currently open in the workspace
  schedule: null,      // {blocks, conflicts}
  companion: null,     // GET /api/companion
  dismissedGaps: new Set(),
  localNodes: {},      // dumpId -> [{id, label}] (fallback when POST /tasks is not loaded)
  confirmSpeechDumpId: null,
};

const listeners = new Set();

export function subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); }

export function setState(patch) {
  Object.assign(state, patch);
  for (const fn of listeners) {
    try { fn(state, patch); } catch (e) { console.warn(e); }
  }
}

export function taskById(id) {
  return state.dump ? state.dump.tasks.find((t) => t.id === id) || null : null;
}

export function openGaps() {
  return state.dump ? state.dump.gaps.filter((g) => !g.resolved) : [];
}

// ---------------------------------------------------------------- local prefs
const KEY = {
  onboarded: 'trailmind_onboarded',
  dyslexia: 'trailmind_dyslexia',
  color: 'trailmind_color',
  hidden: 'trailmind_hidden_dumps',
  demo: 'trailmind_demo',
};

function get(k, d = null) { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch { return d; } }
function put(k, v) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch { /* private mode */ } }

export const prefs = {
  get onboarded() { return get(KEY.onboarded) === '1'; },
  set onboarded(v) { put(KEY.onboarded, v ? '1' : null); },
  get dyslexia() { return get(KEY.dyslexia) === '1'; },
  set dyslexia(v) { put(KEY.dyslexia, v ? '1' : '0'); },
  get color() { return get(KEY.color, 'sand'); },
  set color(v) { put(KEY.color, v); },
  get demo() { return get(KEY.demo, 'peak-district'); },
  set demo(v) { put(KEY.demo, v); },
  get hidden() { try { return new Set(JSON.parse(get(KEY.hidden, '[]'))); } catch { return new Set(); } },
  hide(id) { const h = prefs.hidden; h.add(id); put(KEY.hidden, JSON.stringify([...h])); },
};

/** Current mascot look = server wardrobe + local fur colour fallback. */
export function look(extra = {}) {
  const comp = state.companion || {};
  const eq = comp.equipped || {};
  return {
    color: eq.color || comp.color || comp.fur_color || prefs.color,
    hat: eq.hat || null,
    bag: eq.bag || null,
    outfit: eq.outfit || null,
    glasses: eq.glasses || null,
    buddy: eq.companion || null,
    backdrop: eq.backdrop || null,
    ...extra,
  };
}
