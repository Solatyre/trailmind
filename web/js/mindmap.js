// Interactive node-link mind-map: HTML pill nodes + curved dashed SVG edges on dotted paper.
// Drag nodes (pointer or arrow keys), drag background to pan, wheel / toolbar to zoom.
import { h, s, clear, reducedMotion } from './dom.js';

const ROOT = 'root';

function shortLabel(text, max = 34) {
  const t = String(text || '').trim();
  return t.length > max ? t.slice(0, max - 1).trimEnd() + '…' : t;
}

/** Deterministic radial layout in virtual coordinates centred on (0, 0). */
function layout(nodes, edges) {
  const pos = new Map();
  pos.set(ROOT, { x: 0, y: 0 });
  const primary = nodes.filter((n) => n.type === 'task' || n.type === 'idea' || n.type === 'local');
  const emotion = nodes.find((n) => n.type === 'emotion');
  const n = Math.max(primary.length, 1);
  const r1 = Math.max(190, Math.min(380, (n * 150) / (2 * Math.PI)));
  const r2 = r1 + 135;
  const angleOf = new Map();
  primary.forEach((p, i) => {
    const a = -Math.PI / 2 + (i + 0.5) * ((2 * Math.PI) / n);
    angleOf.set(p.id, a);
    pos.set(p.id, { x: Math.cos(a) * r1 * 1.25, y: Math.sin(a) * r1 });
  });
  if (emotion) pos.set(emotion.id, { x: 0, y: -Math.max(110, r1 * 0.5) });
  // Satellites (people, deadlines) sit outside the tasks they belong to.
  const sats = nodes.filter((x) => x.type === 'person' || x.type === 'deadline');
  const used = new Map();
  for (const sat of sats) {
    const linked = edges
      .filter((e) => (e.from === sat.id || e.to === sat.id) && e.kind !== 'relates')
      .map((e) => (e.from === sat.id ? e.to : e.from))
      .filter((id) => angleOf.has(id));
    let a;
    if (linked.length) {
      const xs = linked.map((id) => Math.cos(angleOf.get(id)));
      const ys = linked.map((id) => Math.sin(angleOf.get(id)));
      a = Math.atan2(ys.reduce((p, c) => p + c, 0), xs.reduce((p, c) => p + c, 0));
    } else {
      a = Math.PI / 2;
    }
    const key = Math.round(a * 10);
    const k = used.get(key) || 0;
    used.set(key, k + 1);
    const off = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 0.22;
    const aa = a + (sat.type === 'deadline' ? 0.14 : -0.14) + off;
    pos.set(sat.id, { x: Math.cos(aa) * r2 * 1.25, y: Math.sin(aa) * r2 });
  }
  return pos;
}

function curve(a, b, bend = 0.16) {
  const mx = (a.x + b.x) / 2;
  const my = (a.y + b.y) / 2;
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const cx = mx - dy * bend;
  const cy = my + dx * bend;
  return `M${a.x.toFixed(1)} ${a.y.toFixed(1)} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
}

export function createMindmap(viewport, { onSelect } = {}) {
  const stage = h('div', { class: 'mm-stage' });
  const edgesSvg = s('svg', { class: 'mm-edges', width: 1, height: 1, 'aria-hidden': 'true', focusable: 'false' });
  const nodesLayer = h('div', { class: 'mm-nodes', role: 'list', 'aria-label': 'Mind-map nodes' });
  stage.append(edgesSvg, nodesLayer);
  viewport.append(stage);

  let view = { x: 0, y: 0, k: 1 };
  let positions = new Map();
  let model = { nodes: [], edges: [] };
  let dumpKey = null;
  let userMoved = false;
  let panMode = false;
  const nodeEls = new Map();
  const edgeEls = [];

  function apply() {
    stage.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.k})`;
  }

  function fit() {
    const r = viewport.getBoundingClientRect();
    if (!r.width || !r.height) return;
    let minX = -80, maxX = 80, minY = -30, maxY = 30;
    for (const p of positions.values()) {
      minX = Math.min(minX, p.x - 90); maxX = Math.max(maxX, p.x + 90);
      minY = Math.min(minY, p.y - 26); maxY = Math.max(maxY, p.y + 26);
    }
    const padTop = 56, padBottom = r.width < 560 ? 70 : 120;
    const k = Math.max(0.62, Math.min(1.05, (r.width - 24) / (maxX - minX), (r.height - padTop - padBottom) / (maxY - minY)));
    view = {
      k,
      x: r.width / 2 - ((minX + maxX) / 2) * k,
      y: padTop + (r.height - padTop - padBottom) / 2 - ((minY + maxY) / 2) * k,
    };
    apply();
  }

  function zoom(f, cx, cy) {
    const r = viewport.getBoundingClientRect();
    const px = cx === undefined ? r.width / 2 : cx;
    const py = cy === undefined ? r.height / 2 : cy;
    const k = Math.max(0.3, Math.min(2.4, view.k * f));
    view.x = px - ((px - view.x) * k) / view.k;
    view.y = py - ((py - view.y) * k) / view.k;
    view.k = k;
    userMoved = true;
    stage.classList.toggle('is-animated', !reducedMotion());
    apply();
    setTimeout(() => stage.classList.remove('is-animated'), 220);
  }

  function drawEdges() {
    clear(edgesSvg);
    edgeEls.length = 0;
    for (const e of model.edges) {
      const a = positions.get(e.from);
      const b = positions.get(e.to);
      if (!a || !b) continue;
      const p = s('path', { d: curve(a, b, e.kind === 'relates' ? 0.3 : 0.14), class: `mm-edge mm-edge-${e.kind}` });
      edgesSvg.appendChild(p);
      edgeEls.push({ e, p });
    }
  }

  function refreshEdges() {
    for (const { e, p } of edgeEls) {
      const a = positions.get(e.from);
      const b = positions.get(e.to);
      if (a && b) p.setAttribute('d', curve(a, b, e.kind === 'relates' ? 0.3 : 0.14));
    }
  }

  function place(id) {
    const el = nodeEls.get(id);
    const p = positions.get(id);
    if (el && p) { el.style.left = `${p.x}px`; el.style.top = `${p.y}px`; }
  }

  function nodeEl(n) {
    const el = h('button', {
      type: 'button',
      class: `mm-node mm-${n.type}${n.conflict ? ' is-conflict' : ''}${n.done ? ' is-done' : ''}`,
      'data-testid': n.id === ROOT ? 'mindmap-root' : 'mindmap-node',
      'data-node': n.id,
      role: 'listitem',
      title: n.full || n.label,
      'aria-label': `${n.typeLabel}: ${n.full || n.label}${n.conflict ? ' (overlaps)' : ''}${n.done ? ' (done)' : ''}. Drag or use arrow keys to move.`,
    }, n.conflict ? h('span', { class: 'mm-warn', 'aria-hidden': 'true' }, '⚠ ') : null, n.label);

    let start = null;
    el.addEventListener('pointerdown', (ev) => {
      if (panMode || ev.button !== 0) return;
      ev.stopPropagation();
      const p = positions.get(n.id);
      start = { x: ev.clientX, y: ev.clientY, px: p.x, py: p.y, moved: false };
      el.setPointerCapture(ev.pointerId);
    });
    el.addEventListener('pointermove', (ev) => {
      if (!start) return;
      const dx = (ev.clientX - start.x) / view.k;
      const dy = (ev.clientY - start.y) / view.k;
      if (!start.moved && Math.hypot(dx, dy) < 4) return;
      start.moved = true;
      el.classList.add('is-dragging');
      positions.set(n.id, { x: start.px + dx, y: start.py + dy });
      place(n.id);
      refreshEdges();
    });
    const end = () => {
      if (start && start.moved) { el.dataset.dragged = '1'; setTimeout(() => delete el.dataset.dragged, 0); }
      start = null;
      el.classList.remove('is-dragging');
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    el.addEventListener('click', () => {
      if (el.dataset.dragged) return;
      if (onSelect) onSelect(n);
    });
    el.addEventListener('keydown', (ev) => {
      const step = ev.shiftKey ? 40 : 12;
      const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[ev.key];
      if (!d) return;
      ev.preventDefault();
      const p = positions.get(n.id);
      positions.set(n.id, { x: p.x + d[0], y: p.y + d[1] });
      place(n.id);
      refreshEdges();
    });
    return el;
  }

  // Background pan + wheel zoom.
  let pan = null;
  viewport.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0) return;
    if (!panMode && ev.target.closest('.mm-node')) return;
    pan = { x: ev.clientX, y: ev.clientY, vx: view.x, vy: view.y };
    viewport.setPointerCapture(ev.pointerId);
    viewport.classList.add('is-panning');
  });
  viewport.addEventListener('pointermove', (ev) => {
    if (!pan) return;
    view.x = pan.vx + (ev.clientX - pan.x);
    view.y = pan.vy + (ev.clientY - pan.y);
    userMoved = true;
    apply();
  });
  const endPan = () => { pan = null; viewport.classList.remove('is-panning'); };
  viewport.addEventListener('pointerup', endPan);
  viewport.addEventListener('pointercancel', endPan);
  viewport.addEventListener('wheel', (ev) => {
    ev.preventDefault();
    const r = viewport.getBoundingClientRect();
    zoom(ev.deltaY < 0 ? 1.1 : 1 / 1.1, ev.clientX - r.left, ev.clientY - r.top);
  }, { passive: false });

  if (typeof ResizeObserver === 'function') {
    new ResizeObserver(() => { if (!userMoved) fit(); }).observe(viewport);
  }

  /** Build the graph model from a Dump. */
  function render(dump, extra = []) {
    if (!dump) return;
    const key = dump.id;
    const fresh = key !== dumpKey;
    const conflictIds = new Set();
    for (const g of dump.gaps || []) {
      if (!g.resolved && (g.kind === 'overlap' || g.kind === 'contradiction')) g.task_ids.forEach((i) => conflictIds.add(i));
    }
    const byId = new Map((dump.tasks || []).map((t) => [t.id, t]));
    const typeLabel = { task: 'Task', idea: 'Idea', person: 'Person', deadline: 'When', emotion: 'Feeling', local: 'Note' };
    const nodes = [{ id: ROOT, type: 'root', label: "Today's dump", typeLabel: 'Centre' }];
    for (const n of (dump.mindmap && dump.mindmap.nodes) || []) {
      const tid = /^[ti]:(\d+)$/.exec(n.id);
      const t = tid ? byId.get(Number(tid[1])) : null;
      nodes.push({
        id: n.id, type: n.type, typeLabel: typeLabel[n.type] || 'Node',
        full: t ? t.text : n.label, label: shortLabel(t ? t.text : n.label, n.type === 'task' || n.type === 'idea' ? 30 : 22),
        conflict: !!(t && conflictIds.has(t.id)), done: !!(t && t.status === 'done'), taskId: t ? t.id : null,
      });
    }
    for (const x of extra) nodes.push({ id: x.id, type: 'local', typeLabel: 'Note', label: shortLabel(x.label, 30), full: x.label });
    const edges = [];
    for (const n of nodes) {
      if (n.type === 'task' || n.type === 'idea' || n.type === 'local' || n.type === 'emotion') edges.push({ from: ROOT, to: n.id, kind: 'root' });
    }
    for (const e of (dump.mindmap && dump.mindmap.edges) || []) {
      if (e.kind === 'feels') continue; // keep the canvas calm: feelings hang off the centre only
      edges.push(e);
    }
    model = { nodes, edges };
    const auto = layout(nodes, edges);
    if (fresh) { positions = auto; userMoved = false; dumpKey = key; }
    else { for (const [id, p] of auto) if (!positions.has(id)) positions.set(id, p); }

    clear(nodesLayer);
    nodeEls.clear();
    for (const n of nodes) {
      const el = nodeEl(n);
      nodeEls.set(n.id, el);
      nodesLayer.appendChild(el);
      place(n.id);
    }
    drawEdges();
    if (fresh || !userMoved) requestAnimationFrame(fit);
  }

  return {
    render,
    fit: () => { userMoved = false; fit(); },
    zoomIn: () => zoom(1.2),
    zoomOut: () => zoom(1 / 1.2),
    togglePan() { panMode = !panMode; viewport.classList.toggle('is-panmode', panMode); return panMode; },
    focusTask(taskId) {
      const el = nodeEls.get(`t:${taskId}`) || nodeEls.get(`i:${taskId}`);
      if (!el) return;
      el.classList.add('is-pulse');
      setTimeout(() => el.classList.remove('is-pulse'), 1200);
    },
  };
}
