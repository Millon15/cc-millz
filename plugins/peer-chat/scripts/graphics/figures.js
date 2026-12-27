  // figures: a mermaid or chart fence drawn above its own source rows. Inlined into the page script by
  // webrev_graphics.py; uses the page's names from inside functions only, since none is initialized yet
  const FIGURE_KINDS = {mermaid: 'diagram', chart: 'chart'};
  const MAX_SOURCE = 20000;
  const MAX_SVG = 2000000;
  const MAX_SIDE = 20000;
  const DRAW_TIMEOUT = 10000;
  const DIAGRAM_FONT = '-apple-system, "Helvetica Neue", Arial, sans-serif';
  const HOLDS_SOURCE = '.note, .editor, .agent-note';

  const isFolded = (el) => el.closest('.fig-src.folded') !== null;
  const shownBlocks = () => blocks.filter((el) => !isFolded(el));

  // the figure takes the opening fence line, which has no block of its own on a plain page
  const figureHTML = (token, rows) => {
    const kind = token.info.trim().split(/\s+/)[0];
    if (!Object.hasOwn(FIGURE_KINDS, kind)) return rows;
    const line = token.map[0] + 1;
    return '<div class="fig" data-kind="' + kind + '" data-state="waiting" data-ls="' + line + '" data-le="' + line + '">'
      + '<div class="fig-bar"><span class="fig-kind">' + FIGURE_KINDS[kind] + '</span>'
      + '<button type="button" data-act="out" title="zoom out" disabled>−</button>'
      + '<button type="button" data-act="in" title="zoom in" disabled>+</button>'
      + '<button type="button" data-act="expand" disabled>Expand</button>'
      + '<button type="button" data-act="source" aria-expanded="false">Source</button></div>'
      + '<div class="fig-view"><span class="fig-wait">drawing…</span></div></div>'
      + rows.replace('class="code"', 'class="code fig-src folded"');
  };

  const figures = () => Array.from(contentEl.querySelectorAll('.fig'));
  const sourceOf = (fig) => {
    let el = fig.nextElementSibling;
    while (!el.classList.contains('fig-src')) el = el.nextElementSibling;
    return el;
  };
  const sourceText = (fig) => {
    const rows = sourceOf(fig).querySelectorAll('.cl');
    return Array.from(rows, (row) => row.textContent).join('\n');
  };
  const captionOf = (fig) => {
    let above = (fig.closest('.fig-map') || fig).previousElementSibling;
    while (above && above.matches(HOLDS_SOURCE)) above = above.previousElementSibling;
    const only = above && above.tagName === 'P' && above.childElementCount === 1 && above.firstElementChild;
    return only && only.tagName === 'EM' && only.textContent === above.textContent ? above.textContent : '';
  };
  const nameOf = (fig) => captionOf(fig) || FIGURE_KINDS[fig.dataset.kind] + ' on line ' + fig.dataset.ls;

  // a list right after a numbered diagram is its details panel
  const arrangeMaps = () => {
    for (const fig of figures()) {
      const source = sourceOf(fig);
      const list = source.nextElementSibling;
      if (!/[①-⑦]/.test(source.textContent) || !list || !['OL', 'UL'].includes(list.tagName)) continue;
      const map = document.createElement('div');
      const main = document.createElement('div');
      map.className = 'fig-map';
      main.className = 'fig-main';
      fig.before(map);
      main.append(fig, source);
      map.append(main, list);
    }
  };

  const reasonToStayOpen = (fig, source) => {
    if (fig.dataset.state === 'error') return 'stays open because the figure was not drawn';
    return source.querySelector(HOLDS_SOURCE) ? 'stays open while it holds a note or a card' : '';
  };
  const showSource = (fig, open) => {
    const source = sourceOf(fig);
    const button = fig.querySelector('[data-act="source"]');
    const held = open ? '' : reasonToStayOpen(fig, source);
    button.title = held;
    if (held) return;
    if (!open && cur && source.contains(cur)) setCur(fig, false);
    source.classList.toggle('folded', !open);
    button.setAttribute('aria-expanded', String(open));
    layout();
  };

  const failFigure = (fig, reason) => {
    const line = document.createElement('span');
    line.className = 'fig-error';
    line.textContent = FIGURE_KINDS[fig.dataset.kind] + ' not drawn: ' + String(reason).slice(0, 500);
    fig.querySelector('.fig-view').replaceChildren(line);
    fig.dataset.state = 'error';
    showSource(fig, true);
  };

  // a stage is a scroll box holding one picture; scale is relative to the picture's own size
  const pictureSize = (picture) => ({width: Number(picture.getAttribute('width')), height: Number(picture.getAttribute('height'))});
  const fitScale = (view, mode) => {
    const {width, height} = pictureSize(view.querySelector('.fig-picture'));
    const full = view.closest('#fig-full') !== null;
    const room = {width: view.clientWidth - 24, height: full ? view.clientHeight - 24 : window.innerHeight * 0.7};
    const byWidth = room.width / width;
    if (mode === 'width') return byWidth;
    return Math.min(byWidth, room.height / height, full ? Infinity : 1);
  };
  const zoomTo = (view, scale, mode = '') => {
    const picture = view.querySelector('.fig-picture');
    const {width} = pictureSize(picture);
    const next = Math.min(8, Math.max(0.05, scale));
    const middle = {x: view.scrollLeft + view.clientWidth / 2, y: view.scrollTop + view.clientHeight / 2};
    const ratio = next / (Number(view.dataset.scale) || next);
    picture.style.width = width * next + 'px';
    view.dataset.scale = next;
    view.dataset.mode = mode;
    view.scrollTo(middle.x * ratio - view.clientWidth / 2, middle.y * ratio - view.clientHeight / 2);
    view.classList.toggle('pannable', view.scrollWidth > view.clientWidth || view.scrollHeight > view.clientHeight);
  };
  const fitStage = (view, mode) => zoomTo(view, fitScale(view, mode), mode);
  const zoomBy = (view, factor) => zoomTo(view, Number(view.dataset.scale) * factor);
  const refitStages = () => {
    for (const view of document.querySelectorAll('.fig-view[data-mode="width"], .fig-view[data-mode="whole"]')) fitStage(view, view.dataset.mode);
  };

  // a drag pans; the click that ends it must not open a note
  const wirePan = (view) => {
    let from = null;
    let moved = false;
    view.addEventListener('pointerdown', (ev) => {
      moved = false;
      if (ev.button !== 0 || !view.classList.contains('pannable')) return;
      from = {x: ev.clientX, y: ev.clientY, left: view.scrollLeft, top: view.scrollTop};
    });
    view.addEventListener('pointermove', (ev) => {
      if (!from) return;
      const dx = ev.clientX - from.x;
      const dy = ev.clientY - from.y;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      if (!moved) view.setPointerCapture(ev.pointerId);
      moved = true;
      view.classList.add('panning');
      view.scrollTo(from.left - dx, from.top - dy);
    });
    const end = () => { from = null; view.classList.remove('panning'); };
    view.addEventListener('pointerup', end);
    view.addEventListener('pointercancel', end);
    view.addEventListener('click', (ev) => { if (moved) ev.stopPropagation(); moved = false; });
  };

  const showPicture = (fig, picture) => {
    const view = fig.querySelector('.fig-view');
    picture.classList.add('fig-picture');
    view.replaceChildren(picture);
    fig.dataset.state = 'ready';
    for (const button of fig.querySelectorAll('.fig-bar button')) button.disabled = false;
    fitStage(view, 'whole');
    layout();
  };

  const pictureOf = async (fig, {svg, width, height}) => {
    const sizes = [width, height];
    if (typeof svg !== 'string' || !svg.startsWith('<svg') || svg.length > MAX_SVG) throw new Error('unexpected drawing');
    if (!sizes.every((side) => Number.isFinite(side) && side > 0 && side <= MAX_SIDE)) throw new Error('unexpected drawing size');
    const img = new Image(width, height);
    img.alt = nameOf(fig);
    img.draggable = false;
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    await img.decode();
    return img;
  };

  // the diagram library parses these as colors, and page colors can be color-mix() results, so each is painted
  // over the page color and read back
  const diagramTheme = () => {
    const probe = document.body.appendChild(document.createElement('span'));
    const paint = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
    const resolve = (value) => {
      for (const layer of ['var(--page)', value]) {
        probe.style.color = layer;
        paint.fillStyle = getComputedStyle(probe).color;
        paint.fillRect(0, 0, 1, 1);
      }
      const [r, g, b] = paint.getImageData(0, 0, 1, 1).data;
      return '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('');
    };
    const page = resolve('var(--page)');
    const text = resolve('var(--fg)');
    const box = resolve('color-mix(in srgb, var(--accent) 14%, var(--page))');
    const soft = resolve('color-mix(in srgb, var(--fg) 7%, var(--page))');
    const line = resolve('color-mix(in srgb, var(--fg) 60%, var(--page))');
    const border = resolve('var(--accent)');
    const note = resolve('color-mix(in srgb, var(--warn) 22%, var(--page))');
    probe.remove();
    const light = (hex) => [1, 3, 5].reduce((sum, i) => sum + parseInt(hex.slice(i, i + 2), 16), 0);
    return {
      darkMode: light(page) < light(text), background: page, fontFamily: DIAGRAM_FONT, fontSize: '14px',
      primaryColor: box, primaryTextColor: text, primaryBorderColor: border, lineColor: line, textColor: text,
      secondaryColor: soft, secondaryTextColor: text, tertiaryColor: soft, tertiaryTextColor: text,
      edgeLabelBackground: page, noteBkgColor: note, noteTextColor: text, noteBorderColor: line,
    };
  };

  // the document's text never reaches this page as markup: a frame without network, page or agterm access draws it,
  // and only a checked string comes back, shown as an image
  const openWorker = () => {
    const frame = document.createElement('iframe');
    frame.setAttribute('sandbox', 'allow-scripts');
    frame.setAttribute('aria-hidden', 'true');
    frame.inert = true;
    frame.tabIndex = -1;
    frame.style.cssText = 'position:fixed;left:-10000px;top:0;width:1200px;height:800px;border:0;visibility:hidden';
    let settle = null;
    window.addEventListener('message', (ev) => {
      if (ev.source !== frame.contentWindow || !settle || !ev.data || !settle.expects(ev.data)) return;
      settle.done(ev.data);
    });
    const next = (expects) => new Promise((resolve, reject) => {
      const giveUp = () => {
        // a page behind another session is throttled, which is no reason to give up on the drawing
        if (document.hidden) { timer = setTimeout(giveUp, DRAW_TIMEOUT); return; }
        settle = null;
        reject(new Error('no answer in ' + DRAW_TIMEOUT / 1000 + ' s'));
      };
      let timer = setTimeout(giveUp, DRAW_TIMEOUT);
      settle = {expects, done: (message) => { clearTimeout(timer); settle = null; resolve(message); }};
    });
    const ready = next((message) => message.ready === true).then(() => frame.contentWindow.postMessage({theme: diagramTheme()}, '*'));
    frame.srcdoc = JSON.parse(document.getElementById('fig-worker').textContent);
    document.body.appendChild(frame);
    const draw = async (source) => {
      const id = crypto.getRandomValues(new Uint32Array(4)).join('-');
      const answer = next((message) => message.id === id);
      frame.contentWindow.postMessage({id, source}, '*');
      return answer;
    };
    return {ready, draw, close: () => frame.remove()};
  };

  const drawDiagram = async (worker, fig) => {
    try {
      const source = sourceText(fig);
      if (source.length > MAX_SOURCE) throw new Error('longer than ' + MAX_SOURCE + ' characters');
      const answer = await worker.draw(source);
      if (answer.error !== undefined) throw new Error(answer.error);
      showPicture(fig, await pictureOf(fig, answer));
    } catch (error) {
      failFigure(fig, error.message || error);
    }
  };
  const drawDiagrams = async (figs) => {
    if (!figs.length) return;
    let worker = null;
    try {
      worker = openWorker();
      await worker.ready;
    } catch (error) {
      for (const fig of figs) failFigure(fig, error.message);
      if (worker) worker.close();
      return;
    }
    for (const fig of figs) await drawDiagram(worker, fig);
    worker.close();
  };
  const drawChart = (fig) => {
    try {
      showPicture(fig, renderChart(sourceText(fig)));
    } catch (error) {
      failFigure(fig, error.message);
    }
  };

  // a before and an after figure, one right after the other, share the expanded view
  const pairOf = (fig) => {
    const all = figures();
    const at = all.indexOf(fig);
    const isPair = (a, b) => a && b && /\bbefore\b/i.test(captionOf(a)) && /\bafter\b/i.test(captionOf(b));
    const pair = [[all[at], all[at + 1]], [all[at - 1], all[at]]].find(([a, b]) => isPair(a, b)) || [fig];
    return pair.filter((member) => member.dataset.state === 'ready');
  };
  const paneOf = (fig) => {
    const pane = document.createElement('div');
    const name = document.createElement('div');
    const view = document.createElement('div');
    pane.className = 'fig-pane';
    name.className = 'fig-name';
    view.className = 'fig-view';
    name.textContent = nameOf(fig);
    view.append(fig.querySelector('.fig-picture').cloneNode(true));
    wirePan(view);
    pane.append(name, view);
    return pane;
  };
  const detailsOf = (fig) => {
    const map = fig.closest('.fig-map');
    if (!map) return [];
    const list = map.lastElementChild.cloneNode(true);
    for (const el of list.querySelectorAll(HOLDS_SOURCE)) el.remove();
    for (const el of list.querySelectorAll('[data-ls]')) { delete el.dataset.ls; delete el.dataset.le; }
    const details = document.createElement('div');
    details.className = 'fig-details';
    details.append(list);
    return [details];
  };

  let closeFull = null;
  const expandFigure = (fig, opener) => {
    const full = document.createElement('div');
    full.id = 'fig-full';
    full.setAttribute('role', 'dialog');
    full.setAttribute('aria-modal', 'true');
    full.setAttribute('aria-label', nameOf(fig));
    full.innerHTML = '<div class="fig-bar"><span class="fig-kind">drag to pan · + − zoom · w width · 0 whole · esc close</span>'
      + '<button type="button" data-act="out" title="zoom out">−</button><button type="button" data-act="in" title="zoom in">+</button>'
      + '<button type="button" data-act="width">width</button><button type="button" data-act="whole">whole</button>'
      + '<button type="button" data-act="close">Close</button></div><div class="fig-body"></div>';
    full.querySelector('.fig-body').append(...pairOf(fig).map(paneOf), ...detailsOf(fig));
    const behind = Array.from(document.body.children);
    const wasInert = behind.map((el) => el.inert);
    const focusBack = editing ? editing.ta : opener;
    for (const el of behind) el.inert = true;
    document.body.appendChild(full);
    const views = Array.from(full.querySelectorAll('.fig-view'));
    const acts = {
      in: () => views.forEach((view) => zoomBy(view, 1.25)),
      out: () => views.forEach((view) => zoomBy(view, 0.8)),
      width: () => views.forEach((view) => fitStage(view, 'width')),
      whole: () => views.forEach((view) => fitStage(view, 'whole')),
      left: () => views.forEach((view) => view.scrollBy(-60, 0)),
      right: () => views.forEach((view) => view.scrollBy(60, 0)),
      up: () => views.forEach((view) => view.scrollBy(0, -60)),
      down: () => views.forEach((view) => view.scrollBy(0, 60)),
      close: () => {
        closeFull = null;
        full.remove();
        behind.forEach((el, i) => { el.inert = wasInert[i]; });
        focusBack.focus({preventScroll: true});
      },
    };
    closeFull = acts;
    full.addEventListener('click', (ev) => {
      const button = ev.target.closest('button');
      if (button) acts[button.dataset.act]();
    });
    acts.whole();
    full.querySelector('[data-act="close"]').focus();
  };
  const FULL_KEYS = {
    Escape: 'close', '+': 'in', '=': 'in', '-': 'out', w: 'width', 0: 'whole',
    ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down',
  };
  // no key reaches the review behind the expanded view, where Escape would cancel it and ⌘↵ submit it
  window.addEventListener('keydown', (ev) => {
    if (!closeFull) return;
    ev.stopImmediatePropagation();
    if (ev.metaKey || ev.ctrlKey || ev.altKey || !Object.hasOwn(FULL_KEYS, ev.key)) return;
    ev.preventDefault();
    closeFull[FULL_KEYS[ev.key]]();
  }, true);

  const wireFigure = (fig) => {
    const view = fig.querySelector('.fig-view');
    const bar = fig.querySelector('.fig-bar');
    const acts = {
      in: () => { zoomBy(view, 1.25); layout(); },
      out: () => { zoomBy(view, 0.8); layout(); },
      expand: (button) => expandFigure(fig, button),
      source: () => showSource(fig, isFolded(sourceOf(fig))),
    };
    bar.addEventListener('click', (ev) => {
      const button = ev.target.closest('button');
      if (!button) return;
      ev.stopPropagation();
      acts[button.dataset.act](button);
    });
    // the page takes Enter for a note on the current line and Space for paging
    bar.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' || ev.key === ' ') ev.stopPropagation(); });
    wirePan(view);
  };

  // runs once the page has its cards and restored notes, so their rows are known
  const startFigures = () => {
    const all = figures();
    for (const fig of all) {
      wireFigure(fig);
      if (sourceOf(fig).querySelector(HOLDS_SOURCE)) showSource(fig, true);
    }
    window.addEventListener('resize', () => { refitStages(); layout(); });
    all.filter((fig) => fig.dataset.kind === 'chart').forEach(drawChart);
    drawDiagrams(all.filter((fig) => fig.dataset.kind === 'mermaid'));
  };
