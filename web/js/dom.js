// Safe DOM builders. Never uses innerHTML: all text goes through textContent.
export const SVG_NS = 'http://www.w3.org/2000/svg';

const PROPS = new Set(['value', 'checked', 'disabled', 'selected', 'hidden', 'readOnly', 'type']);

function apply(el, attrs, isSvg) {
  for (const [key, val] of Object.entries(attrs || {})) {
    if (val === null || val === undefined || val === false) continue;
    if (key === 'text') { el.textContent = String(val); continue; }
    if (key === 'class') { el.setAttribute('class', val); continue; }
    if (key.startsWith('on') && typeof val === 'function') { el.addEventListener(key.slice(2).toLowerCase(), val); continue; }
    if (!isSvg && PROPS.has(key)) { el[key] = val; continue; }
    el.setAttribute(key, val === true ? '' : String(val));
  }
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

/** HTML element builder. */
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  apply(el, attrs, false);
  append(el, children);
  return el;
}

/** SVG element builder (createElementNS). */
export function s(tag, attrs, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  apply(el, attrs, true);
  append(el, children);
  return el;
}

export function clear(el) {
  while (el && el.firstChild) el.removeChild(el.firstChild);
  return el;
}

export function $(sel, root = document) { return root.querySelector(sel); }
export function $all(sel, root = document) { return Array.from(root.querySelectorAll(sel)); }

export function reducedMotion() {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** Parse naive local ISO 'YYYY-MM-DDTHH:MM:SS' into a local Date. */
export function parseIso(iso) {
  if (!iso || typeof iso !== 'string') return null;
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?/);
  if (!m) return null;
  return new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0));
}

const pad = (n) => String(n).padStart(2, '0');
export function toIso(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}
export function fmtTime(d) { return d ? `${pad(d.getHours())}:${pad(d.getMinutes())}` : ''; }
export function fmtDay(d) {
  if (!d) return '';
  return d.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'short' });
}

/** Stable small string hash (deterministic). */
export function hash(str) {
  let x = 2166136261;
  for (let i = 0; i < str.length; i++) { x ^= str.charCodeAt(i); x = Math.imul(x, 16777619); }
  return x >>> 0;
}
