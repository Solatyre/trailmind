// Relative /api/* client. No other network access.
async function req(method, path, body) {
  const opts = { method, headers: { Accept: 'application/json' } };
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

/** True when an error means "this optional route is not loaded on the server yet". */
export function isMissingRoute(err) {
  return !!err && (err.status === 404 || err.status === 405 || err.status === 501) &&
    (err.code === 'not_found' || err.code === 'method_not_allowed' || /^http_/.test(err.code || '') || err.status === 405);
}

export const api = {
  health: () => req('GET', '/api/health'),
  demos: () => req('GET', '/api/demos'),
  createDump: (transcript, title, voiceStress) => {
    const body = { transcript };
    if (title) body.title = title;
    if (typeof voiceStress === 'number' && voiceStress > 0) body.voice_stress = Math.round(voiceStress);
    return req('POST', '/api/dumps', body);
  },
  sttStatus: () => req('GET', '/api/stt/status'),
  listDumps: () => req('GET', '/api/dumps'),
  getDump: (id) => req('GET', `/api/dumps/${enc(id)}`),
  deleteDump: (id) => req('DELETE', `/api/dumps/${enc(id)}`),
  addTask: (id, title) => req('POST', `/api/dumps/${enc(id)}/tasks`, { title }),
  preview: (id, transcript) => req('POST', `/api/dumps/${enc(id)}/parse-preview`, { transcript }),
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
