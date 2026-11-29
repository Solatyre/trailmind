// Relative /api/* client. No other network access.
async function req(method, path, body, headers) {
  const opts = { method, headers: { Accept: 'application/json' } };
  if (headers) for (const [k, v] of Object.entries(headers)) if (v != null) opts.headers[k] = String(v);
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    const err = new Error('The local TrailMind server is not reachable.');
    err.code = 'offline';
    throw err;
  }
  const ct = res.headers.get('content-type') || '';
  let data = null;
  if (ct.includes('json')) {
    try { data = await res.json(); } catch { data = null; }
  } else {
    data = await res.text();
  }
  if (!res.ok) {
    const env = data && typeof data === 'object' ? data.error : null;
    const err = new Error((env && env.message) || `Request failed (${res.status})`);
    err.code = (env && env.code) || 'http_' + res.status;
    err.status = res.status;
    throw err;
  }
  return data;
}

const enc = encodeURIComponent;

/** Header pinning the parser clock to 08:00 today (browser local date), for deterministic sample demos. */
export function demoNowHeaders(date = new Date()) {
  const p = (n) => String(n).padStart(2, '0');
  return { 'X-TrailMind-Now': `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}T08:00:00` };
}

/** True when an error means "this optional route is not loaded on the server yet". */
export function isMissingRoute(err) {
  return !!err && (err.status === 404 || err.status === 405 || err.status === 501) &&
    (err.code === 'not_found' || err.code === 'method_not_allowed' || /^http_/.test(err.code || '') || err.status === 405);
}

export const api = {
  health: () => req('GET', '/api/health'),
  demos: () => req('GET', '/api/demos'),
  createDump: (transcript, title, voiceStress, headers, mode) => {
    const body = { transcript };
    if (title) body.title = title;
    if (mode) body.mode = mode;
    if (typeof voiceStress === 'number' && voiceStress > 0) body.voice_stress = Math.round(voiceStress);
    return req('POST', '/api/dumps', body, headers);
  },
  sttStatus: () => req('GET', '/api/stt/status'),
  sttVocab: () => req('GET', '/api/stt/vocab'),
  learnSttContext: (text, kind) => req('POST', '/api/stt/learn', kind ? { text, kind } : { text }),
  deleteSttVocab: (word) => req('DELETE', `/api/stt/vocab/${enc(word)}`),
  listDumps: () => req('GET', '/api/dumps'),
  getDump: (id) => req('GET', `/api/dumps/${enc(id)}`),
  deleteDump: (id) => req('DELETE', `/api/dumps/${enc(id)}`),
  addTask: (id, title) => req('POST', `/api/dumps/${enc(id)}/tasks`, { title }),
  preview: (id, transcript, headers) => req('POST', `/api/dumps/${enc(id)}/parse-preview`, { transcript }, headers),
  previewText: (transcript, headers) => req('POST', '/api/parse-preview', { transcript }, headers),
  patchTask: (taskId, patch) => req('PATCH', `/api/tasks/${enc(taskId)}`, patch),
  answer: (id, gapId, answer) => req('POST', `/api/dumps/${enc(id)}/answer`, { gap_id: gapId, answer }),
  schedule: (id) => req('GET', `/api/dumps/${enc(id)}/schedule`),
  resolveOverlaps: (id) => req('POST', `/api/dumps/${enc(id)}/resolve-overlaps`),
  draft: (dumpId, taskId, tone) => req('POST', '/api/drafts', { dump_id: dumpId, task_id: taskId, tone }),
  qrSvg: (data) => req('GET', `/api/qr.svg?data=${enc(data)}`),
  handoff: (id) => req('POST', `/api/dumps/${enc(id)}/handoff`),
  importHandoff: (payload) => req('POST', '/api/handoff/import', { payload }),
  companion: () => req('GET', '/api/companion'),
  equip: (slot, itemId, color) => {
    const body = {};
    if (slot) body.slot = slot;
    if (itemId !== undefined) body.item_id = itemId;
    if (color) body.color = color;
    return req('POST', '/api/companion/equip', body);
  },
  exportUrl: (id, ext) => `/api/dumps/${enc(id)}/export.${ext}`,
};
