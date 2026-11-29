// Tiny hand-drawn inline SVG icon set (24px grid, currentColor). Always aria-hidden.
import { s } from './dom.js';

const PATHS = {
  mic: ['M12 3.5a3 3 0 0 0-3 3v5.5a3 3 0 0 0 6 0V6.5a3 3 0 0 0-3-3z', 'M5.5 11.5a6.5 6.5 0 0 0 13 0', 'M12 18v3', 'M8.5 21h7'],
  micOff: ['M15 10V6.5a3 3 0 0 0-5.6-1.5', 'M9 9v3a3 3 0 0 0 4.6 2.5', 'M5.5 11.5a6.5 6.5 0 0 0 10.4 5.2', 'M18.5 11.5a6.4 6.4 0 0 1-.6 2.7', 'M12 18v3', 'M8.5 21h7', 'M3.5 3.5l17 17'],
  stop: ['M7 7h10v10H7z'],
  vault: ['M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 17.5z', 'M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z', 'M12 7v2.5', 'M12 14.5V17', 'M7 20v1.5', 'M17 20v1.5'],
  hanger: ['M12 7.5a2 2 0 1 1 2-2c0 1.2-2 1.6-2 3.2', 'M12 8.7 3.5 15.2a1.3 1.3 0 0 0 .8 2.3h15.4a1.3 1.3 0 0 0 .8-2.3z'],
  spacing: ['M4 7h4', 'M6 7v10', 'M10.5 17 14 7l3.5 10', 'M11.6 14h4.8', 'M3 20.5h18', 'M5.5 19l-2 1.5 2 1.5', 'M18.5 19l2 1.5-2 1.5'],
  close: ['M6 6l12 12', 'M18 6 6 18'],
  check: ['M5 12.5l4.5 4.5L19 7.5'],
  plus: ['M12 5v14', 'M5 12h14'],
  minus: ['M5 12h14'],
  pan: ['M12 3v18', 'M3 12h18', 'M9.5 5.5 12 3l2.5 2.5', 'M9.5 18.5 12 21l2.5-2.5', 'M5.5 9.5 3 12l2.5 2.5', 'M18.5 9.5 21 12l-2.5 2.5'],
  search: ['M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13z', 'M15.5 15.5 20 20'],
  trash: ['M4.5 7h15', 'M9.5 7V4.5h5V7', 'M6.5 7l1 12.5h9l1-12.5', 'M10.5 11v5.5', 'M13.5 11v5.5'],
  speaker: ['M4 9.5h3.5L12 5.5v13l-4.5-4H4z', 'M15.5 9a4 4 0 0 1 0 6', 'M18 6.5a7.5 7.5 0 0 1 0 11'],
  copy: ['M9 9h10v11H9z', 'M5 15V4h10'],
  mail: ['M3.5 6h17v12h-17z', 'M3.5 6.5 12 13l8.5-6.5'],
  chat: ['M4 5h16v11H9l-5 4z'],
  download: ['M12 4v11', 'M7.5 10.5 12 15l4.5-4.5', 'M5 19.5h14'],
  upload: ['M12 15V4', 'M7.5 8.5 12 4l4.5 4.5', 'M5 19.5h14'],
  camera: ['M4 8h3.5L9 5.5h6L16.5 8H20v11H4z', 'M12 10.5a3 3 0 1 0 0 6 3 3 0 0 0 0-6z'],
  pause: ['M8.5 6v12', 'M15.5 6v12'],
  play: ['M8 5.5v13l10-6.5z'],
  moon: ['M19 14.5A7.5 7.5 0 0 1 9.5 5a7.5 7.5 0 1 0 9.5 9.5z'],
  phone: ['M8 3h8a1.5 1.5 0 0 1 1.5 1.5v15A1.5 1.5 0 0 1 16 21H8a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 8 3z', 'M11 18h2'],
  refresh: ['M19 8.5A7.5 7.5 0 0 0 5.5 7', 'M5 4v3.5h3.5', 'M5 15.5A7.5 7.5 0 0 0 18.5 17', 'M19 20v-3.5h-3.5'],
};

export function icon(name, size = 20) {
  const svg = s('svg', {
    viewBox: '0 0 24 24', width: size, height: size, fill: 'none', stroke: 'currentColor',
    'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
    'aria-hidden': 'true', focusable: 'false', class: `icon icon-${name}`,
  });
  for (const d of PATHS[name] || []) svg.appendChild(s('path', { d }));
  if (name === 'play' || name === 'stop') svg.setAttribute('fill', 'currentColor');
  return svg;
}
