// Hand-crafted inline SVG trail critter (owl / bear / cat hybrid) with 6 animated states
// and live wardrobe overlays. Pure createElementNS: no innerHTML, no external assets.
import { s } from './dom.js';

const INK = '#231F20';
const SW = 3;

export const STATES = ['snoozing', 'waving', 'idle', 'listening', 'paused', 'destress'];

/** Fur colours. Sand/Sage/Peach are free; Sky/Honey unlock with brain dumps (local rule). */
export const COLORS = [
  { id: 'sand', name: 'Sand', fill: '#EED7B5', unlockAt: 0 },
  { id: 'sage', name: 'Sage', fill: '#C3DEC9', unlockAt: 0 },
  { id: 'peach', name: 'Peach', fill: '#F4C4B4', unlockAt: 0 },
  { id: 'sky', name: 'Sky', fill: '#C9DCF7', unlockAt: 3 },
  { id: 'honey', name: 'Honey', fill: '#F2D29B', unlockAt: 5 },
];

/**
 * Presentation names for backend catalog ids (the server's ids stay the contract;
 * these are the names the 28-page wardrobe spec shows to people).
 */
export const DISPLAY = {
  'trail-beanie': 'Trail Beanie',
  'trail-cap': 'Trail Cap',
  'mug-hat': 'Mug Hat',
  'wool-beanie': 'Wool Beanie',
  'sun-hat': 'Sun Hat',
  'orange-pack': 'Orange Trail Pack',
  'camp-lantern': 'Camp Lantern',
  'day-pack': 'Day Pack',
  'rain-jacket': 'Camp Lantern',
  'fleece-hoodie': 'Day Pack',
  'explorer-scarf': 'Explorer Scarf',
  'round-specs': 'Round Specs',
  'trail-shades': 'Trail Shades',
  'sunglasses': 'Sunglasses',
  'cozy-headphones': 'Cozy Headphones',
  'star-goggles': 'Star Goggles',
  'fox-friend': 'Fox Friend',
  'owl-buddy': 'Owl Buddy',
  'mountain-goat': 'Mountain Goat',
  'misty-peak': 'Misty Peak',
  'pine-forest': 'Pine Forest',
  'starry-camp': 'Starry Camp',
};

export function displayName(item) {
  if (!item) return '';
  return DISPLAY[item.id] || item.name || item.id;
}

export function colorFill(id) {
  return (COLORS.find((c) => c.id === id) || COLORS[0]).fill;
}

let uid = 0;

const line = (d, extra = {}) => s('path', { d, fill: 'none', stroke: INK, 'stroke-width': SW, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...extra });
const shape = (tag, attrs) => s(tag, { stroke: INK, 'stroke-width': SW, 'stroke-linejoin': 'round', ...attrs });

// ---------------------------------------------------------------- parts
function backdropArt(kind, clipId) {
  if (!kind) return null;
  const g = s('g', { class: 'm-backdrop', 'clip-path': `url(#${clipId})` });
  if (kind === 'misty-peak') {
    g.append(
      s('rect', { x: 0, y: 0, width: 200, height: 220, fill: '#E6EEF8' }),
      s('path', { d: 'M-10 200 L50 112 L86 160 L128 92 L210 200 Z', fill: '#C4D6EC' }),
      s('path', { d: 'M114 112 L128 92 L142 112 Q128 106 114 112Z', fill: '#FFFFFF' }),
    );
  } else if (kind === 'pine-forest') {
    g.append(s('rect', { x: 0, y: 0, width: 200, height: 220, fill: '#E7F2EA' }));
    for (const [x, hgt] of [[24, 90], [52, 120], [150, 116], [178, 88]]) {
      g.append(s('path', { d: `M${x} ${200 - hgt} L${x + 22} 200 L${x - 22} 200 Z`, fill: '#A8D0B3' }));
    }
  } else if (kind === 'starry-camp') {
    g.append(s('rect', { x: 0, y: 0, width: 200, height: 220, fill: '#2E3552' }));
    for (const [x, y, r] of [[30, 40, 2.4], [60, 22, 1.6], [150, 30, 2.2], [178, 64, 1.6], [24, 92, 1.4], [176, 120, 2]]) {
      g.append(s('circle', { cx: x, cy: y, r, fill: '#FFE9A8' }));
    }
  }
  return g;
}

function ear(mirror, fur) {
  const t = mirror ? 'translate(200 0) scale(-1 1)' : null;
  return s('g', { class: 'm-ear', transform: t },
    shape('path', { d: 'M50 80 L45 31 Q46 22 55 26 L90 54 Z', fill: fur }),
    s('path', { d: 'M56 66 L53 40 L78 56 Z', fill: '#F6C3B0' }),
  );
}

function pack(color, small) {
  return small
    ? shape('rect', { class: 'm-pack', x: 30, y: 108, width: 140, height: 66, rx: 22, fill: color })
    : shape('rect', { class: 'm-pack', x: 20, y: 98, width: 160, height: 84, rx: 26, fill: color });
}

function straps(color) {
  const g = s('g', { class: 'm-straps' });
  for (const d of ['M67 84 Q58 122 62 164', 'M133 84 Q142 122 138 164']) {
    g.append(
      s('path', { d, fill: 'none', stroke: INK, 'stroke-width': 15, 'stroke-linecap': 'round' }),
      s('path', { d, fill: 'none', stroke: color, 'stroke-width': 9, 'stroke-linecap': 'round' }),
    );
  }
  return g;
}

function eyesOpen() {
  const g = s('g', { class: 'm-eyes-open' });
  for (const x of [76, 124]) {
    g.append(
      s('ellipse', { cx: x, cy: 104, rx: 10, ry: 11.5, fill: INK }),
      s('circle', { cx: x + 3.5, cy: 99.5, r: 3.8, fill: '#FFFFFF' }),
      s('circle', { cx: x - 3, cy: 108.5, r: 1.7, fill: '#FFFFFF' }),
    );
  }
  return g;
}

function eyesClosed() {
  return s('g', { class: 'm-eyes-closed' },
    line('M65 103 Q76 113 87 103'),
    line('M113 103 Q124 113 135 103'),
  );
}

function hatArt(id) {
  if (!id) return null;
  const g = s('g', { class: 'm-hat' });
  if (id === 'trail-beanie') { // Trail Beanie: forest green + orange rim + pom-pom
    g.append(
      shape('path', { d: 'M48 70 Q46 20 100 17 Q154 20 152 70 Z', fill: '#2F6B4F' }),
      s('path', { d: 'M72 30 Q76 50 74 66 M100 22 L100 66 M128 30 Q124 50 126 66', fill: 'none', stroke: '#245A41', 'stroke-width': 2.4, 'stroke-linecap': 'round' }),
      shape('rect', { x: 42, y: 60, width: 116, height: 17, rx: 8.5, fill: '#E8832A' }),
      shape('circle', { cx: 100, cy: 14, r: 9, fill: '#E8832A' }),
    );
  } else if (id === 'meadow-cap') { // Cream & forest camp cap
    g.append(
      shape('path', { d: 'M50 68 Q52 24 100 24 Q148 24 150 68 Z', fill: '#F5EFE2' }),
      shape('path', { d: 'M44 66 Q100 56 170 70 Q138 78 44 66 Z', fill: '#2F6B4F' }),
      shape('circle', { cx: 100, cy: 48, r: 9, fill: '#2F6B4F' }),
      s('path', { d: 'M96 49 L100 42 L104 49 Z', fill: '#F5EFE2' }),
    );
  } else if (id === 'trail-cap') { // Olive hiker cap with curved brim
    g.append(
      shape('path', { d: 'M50 68 Q52 24 100 24 Q148 24 150 68 Z', fill: '#5B7C59' }),
      shape('path', { d: 'M44 66 Q100 56 170 70 Q138 78 44 66 Z', fill: '#3E5A3D' }),
      shape('circle', { cx: 100, cy: 23, r: 4, fill: '#E8832A' }),
    );
  } else if (id === 'wool-beanie') { // Cozy berry knit beanie
    g.append(
      shape('path', { d: 'M48 70 Q48 22 100 19 Q152 22 152 70 Z', fill: '#A8424B' }),
      shape('rect', { x: 43, y: 60, width: 114, height: 16, rx: 8, fill: '#873038' }),
      shape('circle', { cx: 100, cy: 15, r: 8.5, fill: '#F2D29B' }),
    );
  } else if (id === 'sun-hat') {
    g.append(
      shape('ellipse', { cx: 100, cy: 63, rx: 86, ry: 15, fill: '#F2D29B' }),
      shape('path', { d: 'M58 63 Q60 20 100 20 Q140 20 142 63 Z', fill: '#F2D29B' }),
      s('path', { d: 'M60 51 Q100 58 140 51 L141 60 Q100 67 59 60 Z', fill: '#2E7D5B' }),
    );
  } else if (id === 'mug-hat') { // Mug Hat: a tiny steaming mug balanced on the head
    g.append(
      s('path', { class: 'm-steam', d: 'M92 12 q-5 -7 0 -14 q5 -7 0 -14', fill: 'none', stroke: '#9AA3B2', 'stroke-width': 2.6, 'stroke-linecap': 'round' }),
      s('path', { class: 'm-steam m-steam-2', d: 'M108 12 q-5 -7 0 -14 q5 -7 0 -14', fill: 'none', stroke: '#9AA3B2', 'stroke-width': 2.6, 'stroke-linecap': 'round' }),
      line('M120 30 q15 0 15 11 q0 11 -15 11'),
      shape('rect', { x: 78, y: 20, width: 44, height: 38, rx: 7, fill: '#FFFFFF' }),
      s('ellipse', { cx: 100, cy: 23, rx: 19, ry: 4, fill: '#8B5E3C' }),
      s('rect', { x: 84, y: 38, width: 32, height: 6, rx: 3, fill: '#E0523D' }),
    );
  }
  return g;
}

function glassesArt(id) {
  if (!id) return null;
  const g = s('g', { class: 'm-glasses' });
  if (id === 'round-specs' || id === 'starter-specs') {
    g.append(
      shape('circle', { cx: 76, cy: 104, r: 16, fill: 'rgba(201,220,247,0.28)' }),
      shape('circle', { cx: 124, cy: 104, r: 16, fill: 'rgba(201,220,247,0.28)' }),
      line('M92 102 Q100 95 108 102'),
    );
  } else if (id === 'trail-shades' || id === 'sunglasses') { // Trail Shades
    g.append(
      shape('rect', { x: 57, y: 93, width: 38, height: 23, rx: 10, fill: '#2B3440' }),
      shape('rect', { x: 105, y: 93, width: 38, height: 23, rx: 10, fill: '#2B3440' }),
      line('M95 101 Q100 97 105 101'),
      s('path', { d: 'M63 99 L72 99 M111 99 L120 99', stroke: '#FFFFFF', 'stroke-width': 2.4, 'stroke-linecap': 'round', opacity: 0.7 }),
    );
  } else if (id === 'cozy-headphones') {
    g.append(
      s('path', { d: 'M38 96 Q36 20 100 19 Q164 20 162 96', fill: 'none', stroke: INK, 'stroke-width': 11, 'stroke-linecap': 'round' }),
      s('path', { d: 'M38 96 Q36 20 100 19 Q164 20 162 96', fill: 'none', stroke: '#9FD0B0', 'stroke-width': 5, 'stroke-linecap': 'round' }),
      shape('rect', { x: 22, y: 84, width: 24, height: 40, rx: 11, fill: '#8DBF9E' }),
      shape('rect', { x: 154, y: 84, width: 24, height: 40, rx: 11, fill: '#8DBF9E' }),
    );
  } else if (id === 'star-goggles') {
    g.append(
      s('path', { d: 'M34 102 L60 102 M140 102 L166 102', stroke: '#4E8FB8', 'stroke-width': 6, 'stroke-linecap': 'round' }),
      s('circle', { cx: 76, cy: 104, r: 16, fill: 'rgba(201,220,247,0.35)', stroke: '#4E8FB8', 'stroke-width': 6 }),
      s('circle', { cx: 124, cy: 104, r: 16, fill: 'rgba(201,220,247,0.35)', stroke: '#4E8FB8', 'stroke-width': 6 }),
      line('M92 102 Q100 96 108 102'),
    );
  }
  return g;
}

function lantern() {
  return s('g', { class: 'm-lantern' },
    s('circle', { class: 'm-glow', cx: 24, cy: 152, r: 30, fill: '#FFD27A', opacity: 0.28 }),
    s('circle', { class: 'm-glow', cx: 24, cy: 152, r: 18, fill: '#FFE3A3', opacity: 0.5 }),
    line('M17 134 Q24 121 31 134'),
    shape('rect', { x: 12, y: 133, width: 24, height: 8, rx: 3, fill: '#5C4636' }),
    shape('rect', { x: 14, y: 140, width: 20, height: 25, rx: 5, fill: '#F7C548' }),
    s('rect', { x: 20, y: 145, width: 8, height: 14, rx: 4, fill: '#FFF6D6' }),
  );
}

function hoodieArt() {
  return s('g', { class: 'm-hoodie' },
    shape('path', { d: 'M36 132 Q100 154 164 132 Q170 176 146 188 L54 188 Q30 176 36 132 Z', fill: '#4E8272' }),
    shape('rect', { x: 74, y: 158, width: 52, height: 22, rx: 9, fill: '#3E6B5D' }),
    s('path', { d: 'M86 142 L84 164 M114 142 L116 164', stroke: '#FAF3E6', 'stroke-width': 3.2, 'stroke-linecap': 'round' }),
    s('circle', { cx: 84, cy: 165, r: 3, fill: '#FAF3E6' }),
    s('circle', { cx: 116, cy: 165, r: 3, fill: '#FAF3E6' }),
  );
}

function raincoatArt() {
  return s('g', { class: 'm-raincoat' },
    shape('path', { d: 'M34 130 Q100 150 166 130 Q173 178 148 190 L52 190 Q27 178 34 130 Z', fill: '#F2B84B' }),
    line('M100 144 L100 188', { 'stroke-width': 3 }),
    s('circle', { cx: 92, cy: 156, r: 3.2, fill: '#5C4636' }),
    s('circle', { cx: 92, cy: 170, r: 3.2, fill: '#5C4636' }),
    shape('path', { d: 'M62 132 Q80 148 98 140 L84 128 Z', fill: '#E5A332' }),
    shape('path', { d: 'M138 132 Q120 148 102 140 L116 128 Z', fill: '#E5A332' }),
  );
}

function scarf() {
  return s('g', { class: 'm-scarf' },
    shape('path', { d: 'M46 130 Q100 152 154 130 L157 144 Q100 168 43 144 Z', fill: '#D9584A' }),
    shape('path', { d: 'M126 146 L132 178 L118 180 L114 150 Z', fill: '#D9584A' }),
    s('path', { d: 'M70 141 L74 151 M96 146 L98 156 M122 142 L120 152', stroke: '#F6E3C0', 'stroke-width': 3, 'stroke-linecap': 'round' }),
  );
}

function buddyArt(id) {
  if (!id) return null;
  const g = s('g', { class: 'm-buddy', transform: 'translate(172 186)' });
  const fur = id === 'fox-friend' ? '#E8832A' : id === 'owl-buddy' ? '#A57B5B' : '#F4F1EA';
  if (id === 'mountain-goat') {
    g.append(line('M-8 -12 Q-14 -24 -4 -26'), line('M8 -12 Q14 -24 4 -26'));
  } else {
    g.append(shape('path', { d: 'M-13 -6 L-11 -22 L-2 -12 Z', fill: fur }), shape('path', { d: 'M13 -6 L11 -22 L2 -12 Z', fill: fur }));
  }
  g.append(
    shape('circle', { cx: 0, cy: 0, r: 15, fill: fur }),
    s('circle', { cx: -5, cy: -2, r: 2.4, fill: INK }),
    s('circle', { cx: 5, cy: -2, r: 2.4, fill: INK }),
    s('path', { d: 'M-2.5 4 Q0 6.5 2.5 4', fill: 'none', stroke: INK, 'stroke-width': 2, 'stroke-linecap': 'round' }),
  );
  return g;
}

// ---------------------------------------------------------------- builder
/**
 * Build the mascot SVG.
 * opts: { state, color, hat, outfit, glasses, buddy, backdrop, size, face, label, decorative }
 */
export function mascot(opts = {}) {
  const o = { state: 'idle', color: 'sand', size: 200, ...opts };
  const fur = colorFill(o.color);
  const id = ++uid;
  const clipId = `tm-clip-${id}`;
  const bag = o.bag || o.outfit;
  const dayPack = bag === 'day-pack' || bag === 'fleece-hoodie';
  const hasLantern = bag === 'camp-lantern' || bag === 'rain-jacket';
  const packColor = dayPack ? '#4E8FB8' : '#E8832A';
  const vb = o.face ? '30 14 140 128' : '0 -44 200 266';
  const ratio = o.face ? 128 / 140 : 266 / 200;
  const svg = s('svg', {
    xmlns: 'http://www.w3.org/2000/svg',
    viewBox: vb,
    width: o.size,
    height: Math.round(o.size * ratio),
    class: `mascot is-${o.state}${o.face ? ' is-face' : ''}`,
    'data-state': o.state,
    focusable: 'false',
  });
  if (o.decorative) svg.setAttribute('aria-hidden', 'true');
  else {
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', o.label || `Trail buddy, ${o.state}`);
  }

  svg.append(s('defs', null, s('clipPath', { id: clipId }, s('circle', { cx: 100, cy: 112, r: 98 }))));
  if (!o.face) {
    const bd = backdropArt(o.backdrop, clipId);
    if (bd) svg.append(bd);
  }

  // Floating state props (outside the body so they don't tilt).
  const bars = s('g', { class: 'm-bars' });
  [0, 1, 2, 3, 4].forEach((i) => bars.append(s('rect', { class: `m-bar m-bar-${i}`, x: 74 + i * 11, y: -38, width: 7, height: 28, rx: 3.5, fill: '#E0523D' })));
  const zzz = s('g', { class: 'm-zzz', fill: '#636A75', 'font-family': 'system-ui, sans-serif', 'font-weight': 800 },
    s('text', { class: 'm-z m-z-1', x: 150, y: 34, 'font-size': 16 }, 'z'),
    s('text', { class: 'm-z m-z-2', x: 164, y: 12, 'font-size': 21 }, 'z'),
    s('text', { class: 'm-z m-z-3', x: 178, y: -12, 'font-size': 26 }, 'z'),
  );
  const q = s('text', { class: 'm-question', x: 166, y: 40, 'font-size': 38, 'font-weight': 800, fill: '#1C2128', 'font-family': 'system-ui, sans-serif' }, '?');

  // The critter.
  const body = s('g', { class: 'm-body' });
  const ears = s('g', { class: 'm-ears' }, ear(false, fur), ear(true, fur));
  body.append(
    pack(packColor, dayPack),
    ears,
    shape('ellipse', { class: 'm-fur', cx: 100, cy: 120, rx: 70, ry: 72, fill: fur }),
    s('ellipse', { cx: 100, cy: 151, rx: 42, ry: 33, fill: '#FFF8EE' }),
    s('path', { d: 'M86 142 q3 3 6 0 M108 142 q3 3 6 0 M97 156 q3 3 6 0', fill: 'none', stroke: '#E8D8C3', 'stroke-width': 2, 'stroke-linecap': 'round' }),
    straps(packColor),
    s('ellipse', { class: 'm-cheek', cx: 61, cy: 123, rx: 9.5, ry: 6, fill: '#F2A295' }),
    s('ellipse', { class: 'm-cheek', cx: 139, cy: 123, rx: 9.5, ry: 6, fill: '#F2A295' }),
    eyesOpen(),
    eyesClosed(),
    s('path', { d: 'M94 116 Q100 113.5 106 116 Q103 122 100 122 Q97 122 94 116 Z', fill: INK, stroke: INK, 'stroke-width': 1.5, 'stroke-linejoin': 'round' }),
    line('M91 126 Q95.5 131 100 126 Q104.5 131 109 126', { class: 'm-mouth', 'stroke-width': 2.6 }),
    s('ellipse', { class: 'm-mouth-open', cx: 100, cy: 129, rx: 5, ry: 4.5, fill: INK }),
  );
  if (bag === 'cozy-hoodie' || bag === 'fleece-hoodie') body.append(hoodieArt());
  if (bag === 'trail-raincoat' || bag === 'rain-jacket') body.append(raincoatArt());
  if (bag === 'cozy-scarf' || o.outfit === 'explorer-scarf') body.append(scarf());
  // Arms.
  body.append(
    shape('ellipse', { class: 'm-arm m-arm-left', cx: 34, cy: 144, rx: 12, ry: 17, fill: fur, transform: 'rotate(18 34 144)' }),
    shape('ellipse', { class: 'm-arm m-arm-right', cx: 166, cy: 144, rx: 12, ry: 17, fill: fur, transform: 'rotate(-18 166 144)' }),
    s('g', { class: 'm-arm-wave' }, shape('ellipse', { cx: 172, cy: 90, rx: 12, ry: 17, fill: fur, transform: 'rotate(28 172 90)' })),
  );
  if (hasLantern) body.append(lantern());
  // De-stress props: mug held by both paws + headphones.
  body.append(
    s('g', { class: 'm-mug' },
      s('path', { class: 'm-steam', d: 'M94 132 q-5 -7 0 -14 q5 -7 0 -14', fill: 'none', stroke: '#C9D2E0', 'stroke-width': 2.8, 'stroke-linecap': 'round' }),
      s('path', { class: 'm-steam m-steam-2', d: 'M106 132 q-5 -7 0 -14 q5 -7 0 -14', fill: 'none', stroke: '#C9D2E0', 'stroke-width': 2.8, 'stroke-linecap': 'round' }),
      line('M114 146 q12 0 12 9 q0 9 -12 9'),
      shape('rect', { x: 84, y: 138, width: 32, height: 32, rx: 6, fill: '#FFFFFF' }),
      s('path', { d: 'M92 150 q8 6 16 0', fill: 'none', stroke: '#F2A295', 'stroke-width': 2.6, 'stroke-linecap': 'round' }),
      shape('ellipse', { cx: 82, cy: 158, rx: 10, ry: 9, fill: fur }),
      shape('ellipse', { cx: 118, cy: 158, rx: 10, ry: 9, fill: fur }),
    ),
    s('g', { class: 'm-phones' },
      s('path', { d: 'M38 96 Q36 20 100 19 Q164 20 162 96', fill: 'none', stroke: INK, 'stroke-width': 11, 'stroke-linecap': 'round' }),
      s('path', { d: 'M38 96 Q36 20 100 19 Q164 20 162 96', fill: 'none', stroke: '#9FD0B0', 'stroke-width': 5, 'stroke-linecap': 'round' }),
      shape('rect', { x: 22, y: 84, width: 24, height: 40, rx: 11, fill: '#8DBF9E' }),
      shape('rect', { x: 154, y: 84, width: 24, height: 40, rx: 11, fill: '#8DBF9E' }),
    ),
  );
  const g = glassesArt(o.glasses);
  if (g) body.append(g);
  const hat = hatArt(o.hat);
  if (hat) body.append(hat);
  // Feet last so they sit in front of the round body.
  body.append(
    shape('ellipse', { class: 'm-foot', cx: 72, cy: 192, rx: 22, ry: 12, fill: '#5C4636' }),
    shape('ellipse', { class: 'm-foot', cx: 128, cy: 192, rx: 22, ry: 12, fill: '#5C4636' }),
  );

  svg.append(s('g', { class: 'm-root' }, body, bars, zzz, q));
  const b = o.face ? null : buddyArt(o.buddy);
  if (b) svg.append(b);
  return svg;
}

/** A live mascot slot: keeps the element, swaps state classes cheaply, rebuilds on wardrobe changes. */
export function createMascot(host, opts = {}) {
  let cur = { ...opts };
  let el = mascot(cur);
  let cueTimer = 0;
  host.appendChild(el);
  return {
    get el() { return el; },
    get opts() { return { ...cur }; },
    setState(state) {
      cur.state = state;
      el.setAttribute('class', `mascot is-${state}${cur.face ? ' is-face' : ''}`);
      el.setAttribute('data-state', state);
      if (!cur.decorative) el.setAttribute('aria-label', cur.label || `Trail buddy, ${state}`);
      if (state !== 'listening') {
        el.querySelectorAll('.m-bar').forEach((b) => { b.style.animation = ''; b.style.transform = ''; });
        host.dataset.tone = '';
      }
    },
    react(cue) {
      if (!cue) return;
      clearTimeout(cueTimer);
      el.classList.remove('react-nod', 'react-perk', 'react-empathy', 'react-bounce', 'react-think');
      void el.getBoundingClientRect(); // restart CSS keyframe cleanly
      el.classList.add(`react-${cue}`);
      host.dataset.tone = cue === 'empathy' ? 'empathy' : (cue === 'perk' || cue === 'bounce' ? 'lively' : 'warm');
      const dur = cue === 'empathy' ? 1600 : cue === 'think' ? 1800 : cue === 'perk' ? 950 : 720;
      cueTimer = setTimeout(() => {
        el.classList.remove(`react-${cue}`);
        if (cur.state !== 'listening') host.dataset.tone = '';
      }, dur);
    },
    setLevels(levels) {
      const bars = el.querySelectorAll('.m-bar');
      if (!bars.length) return;
      if (!levels || !levels.length) {
        bars.forEach((b) => { b.style.animation = ''; b.style.transform = ''; });
        return;
      }
      bars.forEach((b, i) => {
        const v = Math.max(0.22, Math.min(1.45, 0.22 + (levels[i] || 0) * 1.65));
        b.style.animation = 'none';
        b.style.transform = `scaleY(${v.toFixed(2)})`;
      });
    },
    update(patch) {
      cur = { ...cur, ...patch };
      const next = mascot(cur);
      el.replaceWith(next);
      el = next;
    },
  };
}
