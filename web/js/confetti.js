// Canvas physics confetti: gravity, drag, spin. Disabled under prefers-reduced-motion.
import { reducedMotion } from './dom.js';

const COLORS = ['#2E7D5B', '#E8832A', '#F2D29B', '#96C9AB', '#C9DCF7', '#F2A295', '#E0523D'];
let canvas = null;
let ctx = null;
let parts = [];
let raf = 0;

function ensureCanvas() {
  if (canvas) return;
  canvas = document.createElement('canvas');
  canvas.className = 'confetti-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  document.body.appendChild(canvas);
  ctx = canvas.getContext('2d');
}

function resize() {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(window.innerWidth * dpr);
  canvas.height = Math.floor(window.innerHeight * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function step() {
  ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
  const G = 0.32, DRAG = 0.985;
  parts = parts.filter((p) => p.life > 0 && p.y < window.innerHeight + 40);
  for (const p of parts) {
    p.vx *= DRAG;
    p.vy = p.vy * DRAG + G;
    p.x += p.vx;
    p.y += p.vy;
    p.rot += p.spin;
    p.life -= 1;
    ctx.save();
    ctx.translate(p.x, p.y);
    ctx.rotate(p.rot);
    ctx.globalAlpha = Math.min(1, p.life / 30);
    ctx.fillStyle = p.color;
    ctx.fillRect(-p.w / 2, -p.h / 2 * Math.abs(Math.cos(p.rot * 2)), p.w, p.h * Math.abs(Math.cos(p.rot * 2)) + 1);
    ctx.restore();
  }
  if (parts.length) raf = requestAnimationFrame(step);
  else { ctx.clearRect(0, 0, window.innerWidth, window.innerHeight); raf = 0; canvas.removeAttribute('data-testid'); }
}

/** Burst confetti from viewport point (x, y). Returns true if it played. */
export function burst(x, y, count = 90) {
  if (reducedMotion()) return false;
  ensureCanvas();
  resize();
  for (let i = 0; i < count; i++) {
    const a = -Math.PI / 2 + (Math.random() - 0.5) * Math.PI * 1.1;
    const v = 6 + Math.random() * 8;
    parts.push({
      x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v,
      w: 6 + Math.random() * 6, h: 8 + Math.random() * 8,
      rot: Math.random() * Math.PI, spin: (Math.random() - 0.5) * 0.4,
      color: COLORS[i % COLORS.length], life: 110 + Math.random() * 50,
    });
  }
  canvas.setAttribute('data-testid', 'confetti');
  if (!raf) raf = requestAnimationFrame(step);
  return true;
}
