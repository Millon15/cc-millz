const parseChart = (source) => {
  if (new TextEncoder().encode(source).length > 65536) throw new Error('Chart exceeds 64 KiB.');
  let chart;
  try {
    chart = JSON.parse(source);
  } catch {
    throw new Error('Invalid chart JSON.');
  }
  const keys = ['form', 'title', 'unit', 'rows'];
  if (!chart || typeof chart !== 'object' || Object.keys(chart).some(key => !keys.includes(key))) {
    throw new Error('Expected a chart with form, title, unit and rows.');
  }
  const {form, title, unit, rows} = chart;
  if (!['bars', 'columns', 'line', 'share'].includes(form)) throw new Error('Unknown chart form.');
  const label = value => typeof value === 'string' && value.trim().length > 0;
  if (!label(title) || typeof unit !== 'string') throw new Error('Supply a title and a unit string.');
  if (!Array.isArray(rows) || !rows.length || rows.length > 200) throw new Error('Expected 1 to 200 rows.');
  for (const [i, row] of rows.entries()) {
    if (!Array.isArray(row) || row.length !== 2 || !label(row[0]) || !Number.isFinite(row[1])) {
      throw new Error('Row ' + (i + 1) + ' needs a label and a finite number.');
    }
  }
  if (form === 'share' && (rows.some(([, v]) => v < 0) || !rows.some(([, v]) => v > 0))) {
    throw new Error('Shares must be nonnegative with a positive total.');
  }
  return {form, title, unit, rows};
};

const renderChart = (source) => {
  const {form, title, unit, rows} = parseChart(source);
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const add = (name, attrs, cls, text) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', name);
    node.setAttribute('class', 'wc-' + cls);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text !== undefined) node.textContent = text;
    svg.appendChild(node);
  };
  const width = 720;
  const left = 20;
  const span = width - 2 * left;
  const sharedUnit = unit.length > 20;
  const heading = sharedUnit ? title + ' (' + unit + ')' : title;
  const exact = v => String(v) + (unit && !sharedUnit ? ' ' + unit : '');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', [heading, ...rows.map(([k, v]) => k + ': ' + exact(v))].join('; '));
  svg.setAttribute('class', 'wc-chart');

  let y = 28;
  const cellWidth = char => char.codePointAt(0) > 255 ? 2 : 1;
  const write = (text, cls, limit) => {
    let line = '';
    let cells = 0;
    for (const char of text) {
      const size = cellWidth(char);
      if (cells + size > limit) {
        add('text', {x: left, y}, cls, line);
        y += 22;
        line = '';
        cells = 0;
      }
      line += char;
      cells += size;
    }
    add('text', {x: left, y}, cls, line);
    y += 22;
  };

  // Normalize before subtraction or summation so finite extremes cannot overflow the scale.
  const peak = Math.max(...rows.map(([, v]) => Math.abs(v))) || 1;
  const values = rows.map(([, v]) => v / peak);
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values);
  const total = values.reduce((sum, v) => sum + v, 0);
  const fraction = v => form === 'share' ? v / total : (v - low) / (high - low || 1);
  const baseline = fraction(0);

  const horizontal = () => {
    rows.forEach(([label, value], i) => {
      const ratio = fraction(values[i]);
      const percentage = (ratio * 100).toFixed(1);
      const repeated = unit.trim() === '%' && percentage === value.toFixed(1);
      const share = form === 'share' && !repeated ? '  (' + percentage + '%)' : '';
      write(label + '   ' + exact(value) + share, 'label', 68);
      add('rect', {x: left, y: y - 10, width: span, height: 12, rx: 3}, 'track');
      add('rect', {x: left + span * Math.min(baseline, ratio), y: y - 10,
        width: span * Math.abs(ratio - baseline), height: 12, rx: 3}, value < 0 ? 'negative' : 'positive');
      if (low < 0) {
        const x = left + span * baseline;
        add('line', {x1: x, x2: x, y1: y - 13, y2: y + 5}, 'axis');
      }
      y += 30;
    });
  };

  const vertical = () => {
    const step = span / rows.length;
    const x = i => left + step * (i + 0.5);
    const fits = text => Array.from(text).reduce((n, char) => n + cellWidth(char), 0) * 10 + 12 <= step;
    const direct = rows.every(([label, v]) => fits(label) && fits(exact(v)));
    const top = y + (direct ? 20 : 0);
    const position = v => top + (1 - fraction(v)) * 200;
    const zero = position(0);
    add('line', {x1: left, x2: left + span, y1: zero, y2: zero}, 'axis');
    if (form === 'line') {
      const points = values.map((v, i) => x(i) + ',' + position(v)).join(' ');
      add('polyline', {points}, 'trend');
    }
    const bar = Math.min(72, step * 0.72);
    values.forEach((v, i) => {
      const pos = position(v);
      if (form === 'line') {
        add('circle', {cx: x(i), cy: pos, r: Math.min(4, step / 3)}, 'positive');
      } else {
        add('rect', {x: x(i) - bar / 2, y: Math.min(pos, zero), width: bar,
          height: Math.abs(pos - zero)}, v < 0 ? 'negative' : 'positive');
      }
      if (direct) {
        const [label, value] = rows[i];
        const center = {x: x(i), 'text-anchor': 'middle'};
        add('text', {...center, y: pos + (v < 0 ? 20 : -10)}, 'value', exact(value));
        add('text', {...center, y: top + 244}, 'label', label);
      } else if (i % Math.ceil(40 / step) === 0) {
        add('text', {x: x(i), y: top + 224, 'text-anchor': 'middle'}, 'label', String(i + 1));
      }
    });
    y = top + 266;
    if (direct) return;
    rows.forEach(([label, v], i) => write((i + 1) + '. ' + label + '   ' + exact(v), 'label', 68));
  };

  write(heading, 'title', 56);
  if (form === 'bars' || form === 'share') horizontal();
  else vertical();
  svg.setAttribute('width', String(width));
  svg.setAttribute('height', String(y));
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + y);
  return svg;
};
