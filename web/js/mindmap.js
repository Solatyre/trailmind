// Interactive node-link mind-map: HTML pill nodes + curved dashed SVG edges on dotted paper.
// Drag nodes (pointer or arrow keys), drag background to pan, wheel / toolbar to zoom.
import { h, s, clear, reducedMotion } from './dom.js';

const ROOT = 'root';

function fullLabel(text) {
  return String(text || '').trim();
}

/**
 * Usable panel box (CSS px) for the layout: the viewport minus the floating toolbar
 * above and the follow-up dock below. Deterministic for a given panel size.
 */
function panelBox(viewport) {
  const r = viewport.getBoundingClientRect();
  const w = r.width || 1100;
  const hgt = r.height || 640;
  const narrow = w < 560;
  let padTop = narrow ? 52 : 56;
  let padBottom = narrow ? 70 : 120;
  const host = viewport.parentElement;
  if (r.height && host) {
    const bar = host.querySelector('.mm-toolbar');
    const dock = host.querySelector('.mm-dock');
    const br = bar ? bar.getBoundingClientRect() : null;
    const dr = dock ? dock.getBoundingClientRect() : null;
    padTop = br && br.height ? Math.max(8, br.bottom - r.top + 8) : 8;
    padBottom = dr && dr.height ? Math.max(8, r.bottom - dr.top + 8) : 8;
    // Never let the overlays squeeze the map below a usable strip.
    const minH = Math.min(hgt * 0.5, 160);
    if (hgt - padTop - padBottom < minH) {
      const over = minH - (hgt - padTop - padBottom);
      padBottom = Math.max(8, padBottom - over);
    }
  }
  return {
    w, h: hgt, narrow,
    padX: 10,
    padTop,
    padBottom,
    hw: narrow ? 84 : 130, // half of the CSS max-width of a node
    hh: 28, // half of a multi-line node
  };
}

/**
 * Deterministic radial layout in virtual coordinates centred on (0, 0).
 * The outer ring is constrained to the panel so nodes stay visible at scale 1.
 */
function layout(nodes, edges, box, sizes = null) {
  const pos = new Map();
  const rootNode = nodes.find((n) => n.type === 'root' || n.level === 0);
  const rootId = rootNode ? rootNode.id : ROOT;
  pos.set(rootId, { x: 0, y: 0 });

  const szOf = (id) => (sizes && sizes.get(id)) || { w: box ? box.hw * 2 : 200, h: box ? box.hh * 2 : 56 };
  const isNested = nodes.some((n) => typeof n.level === 'number');
  if (isNested) {
    const lvl1 = nodes.filter((n) => n.level === 1);
    const lvl2 = nodes.filter((n) => n.level === 2);
    const other = nodes.filter((n) => n.id !== rootId && n.level !== 1 && n.level !== 2);
    const n1 = Math.max(lvl1.length, 1);
    const rootSz = szOf(rootId);
    const avgW1 = lvl1.length ? lvl1.reduce((s, n) => s + szOf(n.id).w, 0) / lvl1.length : 160;
    const maxH1 = lvl1.length ? Math.max(...lvl1.map((n) => szOf(n.id).h)) : 56;
    const avgW2 = lvl2.length ? lvl2.reduce((s, n) => s + szOf(n.id).w, 0) / lvl2.length : 160;
    const maxH2 = lvl2.length ? Math.max(...lvl2.map((n) => szOf(n.id).h)) : 56;

    let r1 = Math.max(rootSz.h / 2 + maxH1 / 2 + 54, (n1 * (avgW1 * 0.72 + 24)) / (2 * Math.PI), 155);
    let r2 = Math.max(r1 + maxH1 / 2 + maxH2 / 2 + 64, (Math.max(lvl2.length, 1) * (avgW2 * 0.68 + 18)) / (2 * Math.PI));
    let sx = 1.28;
    if (box) {
      const availX = Math.max(40, box.w / 2 - box.padX - box.hw);
      const availY = Math.max(60, (box.h - box.padTop - box.padBottom) / 2 - box.hh);
      const fy = Math.min(1, availY / r2);
      const rx2 = Math.min(r2 * sx, availX);
      // Only compress down to 0.65 in initial placement; relax() + fit() handle larger trees cleanly.
      const fyClamped = Math.max(0.65, fy);
      r1 *= fyClamped; r2 *= fyClamped;
      sx = Math.max(1.0, rx2 / r2);
    }
    const angleOf = new Map();
    lvl1.forEach((p, i) => {
      const a = -Math.PI / 2 + (i + 0.5) * ((2 * Math.PI) / n1);
      angleOf.set(p.id, a);
      pos.set(p.id, { x: Math.cos(a) * r1 * sx, y: Math.sin(a) * r1 });
    });
    const byParent = new Map();
    for (const c of [...lvl2, ...other]) {
      const pid = c.parent_id && angleOf.has(c.parent_id) ? c.parent_id : (lvl1[0] ? lvl1[0].id : rootId);
      if (!byParent.has(pid)) byParent.set(pid, []);
      byParent.get(pid).push(c);
    }
    for (const [pid, children] of byParent) {
      const baseA = angleOf.has(pid) ? angleOf.get(pid) : -Math.PI / 2;
      const spread = Math.min(0.95, 0.36 * Math.max(1, children.length - 1));
      children.forEach((c, idx) => {
        const off = children.length === 1 ? 0 : -spread / 2 + (idx / (children.length - 1)) * spread;
        const a = baseA + off;
        pos.set(c.id, { x: Math.cos(a) * r2 * sx, y: Math.sin(a) * r2 });
      });
    }
    return pos;
  }

  const primary = nodes.filter((n) => n.type === 'task' || n.type === 'idea' || n.type === 'local');
  const emotion = nodes.find((n) => n.type === 'emotion');
  const n = Math.max(primary.length, 1);
  let r1 = Math.max(190, Math.min(380, (n * 150) / (2 * Math.PI)));
  let r2 = r1 + 135;
  let sx = 1.25;
  if (box) {
    const availX = Math.max(40, box.w / 2 - box.padX - box.hw);
    const availY = Math.max(60, (box.h - box.padTop - box.padBottom) / 2 - box.hh);
    const fy = Math.min(1, availY / r2);
    const rx2 = Math.min(r2 * sx, availX);
    r1 *= fy; r2 *= fy;
    sx = rx2 / r2;
  }
  const angleOf = new Map();
  primary.forEach((p, i) => {
    const a = -Math.PI / 2 + (i + 0.5) * ((2 * Math.PI) / n);
    angleOf.set(p.id, a);
    pos.set(p.id, { x: Math.cos(a) * r1 * sx, y: Math.sin(a) * r1 });
  });
  if (emotion) pos.set(emotion.id, { x: 0, y: -Math.max(Math.min(110, r1 * 0.75), r1 * 0.5) });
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
    pos.set(sat.id, { x: Math.cos(aa) * r2 * sx, y: Math.sin(aa) * r2 });
  }
  return pos;
}

/**
 * Deterministic overlap relaxation: fixed node order and iteration count, no randomness.
 * Pushes overlapping node boxes apart along the axis of least overlap and keeps every
 * box inside the panel bounds (virtual units, centred on 0,0). The root stays put.
 */
function relax(pos, sizes, bounds, rootId = ROOT) {
  const ids = [...pos.keys()];
  const gap = 14;
  const clampP = (id, b) => {
    const p = pos.get(id);
    const sz = sizes.get(id);
    const mx = Math.max(0, b.x - sz.w / 2);
    const my = Math.max(0, b.y - sz.h / 2);
    p.x = Math.max(-mx, Math.min(mx, p.x));
    p.y = Math.max(-my, Math.min(my, p.y));
  };
  let curBounds = { ...bounds };
  for (const id of ids) { pos.set(id, { ...pos.get(id) }); clampP(id, curBounds); }
  for (let pass = 0; pass < 2; pass++) {
    let stillOverlapping = false;
    for (let iter = 0; iter < 180; iter++) {
      let moved = false;
      for (let i = 0; i < ids.length; i++) {
        for (let j = i + 1; j < ids.length; j++) {
          const a = pos.get(ids[i]), b = pos.get(ids[j]);
          const sa = sizes.get(ids[i]), sb = sizes.get(ids[j]);
          const dx = b.x - a.x, dy = b.y - a.y;
          const ox = (sa.w + sb.w) / 2 + gap - Math.abs(dx);
          const oy = (sa.h + sb.h) / 2 + gap - Math.abs(dy);
          if (ox <= 0 || oy <= 0) continue;
          moved = true;
          const wa = ids[i] === rootId ? 0 : ids[j] === rootId ? 1 : 0.5;
          const wb = 1 - wa;
          // Prefer vertical separation (wide pills), unless the horizontal push is much cheaper.
          // If the panel edge blocks that axis, push along the other one instead.
          const sy = dy !== 0 ? Math.sign(dy) : (j % 2 ? 1 : -1);
          const sx = dx !== 0 ? Math.sign(dx) : (j % 2 ? 1 : -1);
          const pushY = () => { a.y -= sy * oy * wa; b.y += sy * oy * wb; };
          const pushX = () => { a.x -= sx * ox * wa; b.x += sx * ox * wb; };
          const before = { ax: a.x, ay: a.y, bx: b.x, by: b.y };
          const vertical = oy <= ox * 1.6;
          if (vertical) pushY(); else pushX();
          clampP(ids[i], curBounds); clampP(ids[j], curBounds);
          const stillY = (sa.h + sb.h) / 2 + gap - Math.abs(b.y - a.y);
          const stillX = (sa.w + sb.w) / 2 + gap - Math.abs(b.x - a.x);
          if (stillX > 0.5 && stillY > 0.5) {
            a.x = before.ax; a.y = before.ay; b.x = before.bx; b.y = before.by;
            if (vertical) pushX(); else pushY();
            clampP(ids[i], curBounds); clampP(ids[j], curBounds);
          }
        }
      }
      stillOverlapping = moved;
      if (!moved) break;
    }
    if (!stillOverlapping) break;
    curBounds = { x: curBounds.x * 1.22, y: curBounds.y * 1.22 };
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

export function createMindmap(viewport, { onSelect, onEdit } = {}) {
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
  let nodesMoved = false;
  const nodeEls = new Map();
  const edgeEls = [];

  function apply() {
    stage.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.k})`;
  }

  function fit() {
    const r = viewport.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const box = panelBox(viewport);
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const [id, p] of positions) {
      const el = nodeEls.get(id);
      const hw = el && el.offsetWidth ? el.offsetWidth / 2 : box.hw;
      const hh = el && el.offsetHeight ? el.offsetHeight / 2 : box.hh;
      minX = Math.min(minX, p.x - hw); maxX = Math.max(maxX, p.x + hw);
      minY = Math.min(minY, p.y - hh); maxY = Math.max(maxY, p.y + hh);
    }
    if (!Number.isFinite(minX)) { minX = -80; maxX = 80; minY = -30; maxY = 30; }
    const availW = r.width - box.padX * 2;
    const availH = r.height - box.padTop - box.padBottom;
    // Containment wins over the preferred scale: every node must stay inside the panel.
    const k = Math.max(0.3, Math.min(1.05, availW / (maxX - minX), Math.max(40, availH) / (maxY - minY)));
    view = {
      k,
      x: r.width / 2 - ((minX + maxX) / 2) * k,
      y: box.padTop + availH / 2 - ((minY + maxY) / 2) * k,
    };
    apply();
  }

  /** Layout + overlap relaxation sized to the panel; deterministic for a given panel and font. */
  function autoLayout() {
    const box = panelBox(viewport);
    viewport.classList.toggle('is-narrow', box.narrow);
    const sizes = new Map();
    for (const n of model.nodes) {
      const el = nodeEls.get(n.id);
      sizes.set(n.id, {
        w: el && el.offsetWidth ? el.offsetWidth : box.hw * 2,
        h: el && el.offsetHeight ? el.offsetHeight : box.hh * 2,
      });
    }
    const pos = layout(model.nodes, model.edges, box, sizes);
    const rootNode = model.nodes.find((n) => n.type === 'root' || n.level === 0);
    const rootId = rootNode ? rootNode.id : ROOT;
    // Crowded panels get a larger virtual canvas (fit() scales it back inside), sized so the
    // node boxes cover at most ~48% of it.
    const availW = box.w - box.padX * 2;
    const availH = Math.max(60, box.h - box.padTop - box.padBottom);
    let need = 0;
    for (const sz of sizes.values()) need += (sz.w + 18) * (sz.h + 18);
    const kMin = Math.max(0.36, Math.min(1, Math.sqrt((availW * availH * 0.48) / Math.max(1, need))));
    const bounds = { x: availW / 2 / kMin, y: availH / 2 / kMin };
    return relax(pos, sizes, bounds, rootId);
  }

  /** Re-run the deterministic layout for the current panel size (only while nothing was moved by hand). */
  function relayout() {
    if (!model.nodes.length || userMoved || nodesMoved) return;
    positions = autoLayout();
    for (const id of nodeEls.keys()) place(id);
    refreshEdges();
    fit();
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
    const catCls = (n.type === 'task' || n.type === 'idea') && n.category ? ` mm-cat-${n.category}` : '';
    const rootNode = model.nodes.find((n) => n.type === 'root' || n.level === 0);
    const rootId = rootNode ? rootNode.id : ROOT;
    const el = h('button', {
      type: 'button',
      class: `mm-node mm-${n.type}${typeof n.level === 'number' ? ` mm-lvl-${n.level}` : ''}${catCls}${n.conflict ? ' is-conflict' : ''}${n.done ? ' is-done' : ''}`,
      'data-testid': n.id === rootId ? 'mindmap-root' : 'mindmap-node',
      'data-node': n.id,
      'data-category': n.category || null,
      role: 'listitem',
      title: n.full || n.label,
      'aria-label': `${n.typeLabel}${n.category ? ` (${n.category})` : ''}: ${n.full || n.label}${n.conflict ? ' (overlaps)' : ''}${n.done ? ' (done)' : ''}. Drag or use arrow keys to move.${n.taskId ? ' Double-click or press Enter or F2 to edit.' : ''}`,
    }, n.conflict ? h('span', { class: 'mm-warn', 'aria-hidden': 'true' }, '⚠ ') : null, h('span', { class: 'mm-label' }, n.label));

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
      nodesMoved = true;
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
    el.addEventListener('dblclick', (ev) => {
      if (!n.taskId || !onEdit) return;
      ev.stopPropagation();
      onEdit(n, el);
    });
    el.addEventListener('keydown', (ev) => {
      if ((ev.key === 'F2' || ev.key === 'Enter') && n.taskId && onEdit) {
        ev.preventDefault();
        onEdit(n, el);
        return;
      }
      const step = ev.shiftKey ? 40 : 12;
      const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[ev.key];
      if (!d) return;
      ev.preventDefault();
      nodesMoved = true;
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
    const ro = new ResizeObserver(() => { if (userMoved) return; if (nodesMoved) fit(); else relayout(); });
    ro.observe(viewport);
    // The follow-up dock grows and shrinks with its question; keep nodes clear of it.
    const dock = viewport.parentElement && viewport.parentElement.querySelector('.mm-dock');
    if (dock) ro.observe(dock);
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
    const rawNodes = (dump.mindmap && dump.mindmap.nodes) || [];
    const isNested = rawNodes.some((n) => typeof n.level === 'number');
    const nodes = isNested ? [] : [{ id: ROOT, type: 'root', label: "Today's dump", typeLabel: 'Centre' }];
    for (const n of rawNodes) {
      const tid = n.task_id != null ? n.task_id : (() => { const m = /^[ti]:(\d+)$/.exec(n.id); return m ? Number(m[1]) : null; })();
      const t = tid != null ? byId.get(Number(tid)) : null;
      const category = n.category || (t && t.category) || null;
      const isRoot = isNested && n.level === 0;
      const labelText = isNested ? n.label : (t ? t.text : n.label);
      nodes.push({
        id: n.id,
        type: isRoot ? 'root' : (n.type || 'task'),
        level: n.level,
        parent_id: n.parent_id || null,
        typeLabel: isRoot ? 'Centre' : (typeLabel[n.type] || 'Node'),
        category,
        full: t ? t.text : n.label,
        label: fullLabel(labelText),
        conflict: !!(t && conflictIds.has(t.id)),
        done: !!(t && t.status === 'done'),
        taskId: t ? t.id : null,
      });
    }
    for (const x of extra) nodes.push({ id: x.id, type: 'local', level: isNested ? 1 : undefined, parent_id: isNested ? (nodes[0] && nodes[0].id) : undefined, typeLabel: 'Note', label: fullLabel(x.label), full: x.label });
    const edges = [];
    if (isNested) {
      const rawEdges = (dump.mindmap && dump.mindmap.edges) || [];
      if (rawEdges.length) {
        for (const e of rawEdges) edges.push(e);
      } else {
        for (const n of nodes) {
          if (n.parent_id) edges.push({ from: n.parent_id, to: n.id, kind: n.level === 1 ? 'root' : 'relates' });
        }
      }
    } else {
      for (const n of nodes) {
        if (n.type === 'task' || n.type === 'idea' || n.type === 'local' || n.type === 'emotion') edges.push({ from: ROOT, to: n.id, kind: 'root' });
      }
      for (const e of (dump.mindmap && dump.mindmap.edges) || []) {
        if (e.kind === 'feels') continue; // keep the canvas calm: feelings hang off the centre only
        edges.push(e);
      }
    }
    model = { nodes, edges };
    if (fresh) { userMoved = false; nodesMoved = false; dumpKey = key; }
    viewport.classList.toggle('is-narrow', panelBox(viewport).narrow);

    clear(nodesLayer);
    nodeEls.clear();
    for (const n of nodes) {
      const el = nodeEl(n);
      nodeEls.set(n.id, el);
      nodesLayer.appendChild(el);
    }
    if (!userMoved && !nodesMoved) positions = autoLayout();
    else {
      const auto = layout(nodes, edges, panelBox(viewport));
      for (const [id, p] of auto) if (!positions.has(id)) positions.set(id, p);
    }
    for (const id of nodeEls.keys()) place(id);
    drawEdges();
    // Re-run once the follow-up dock and toolbar have rendered so their real size is respected.
    if (fresh || !userMoved) requestAnimationFrame(() => { if (!userMoved && !nodesMoved) relayout(); else fit(); });
  }

  return {
    render,
    fit: () => { userMoved = false; if (nodesMoved) fit(); else relayout(); },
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
