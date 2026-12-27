await settled();
const drawn = $$('.fig img').map((i) => new DOMParser().parseFromString(decodeURIComponent(i.src.slice(i.src.indexOf(',') + 1)), 'image/svg+xml'));
const open = () => $$('.fig-src').map((s) => !s.classList.contains('folded'));
const r = {pwned: window.pwned ?? null, states: $$('.fig').map((f) => f.dataset.state), errors: $$('.fig-error').map((e) => e.textContent),
  open: open(), sent: window.sent.length, frames: $$('iframe').length,
  liveMarkup: drawn.flatMap((d) => Array.from(d.querySelectorAll('script, foreignObject, image, [href], [onerror], [onclick]'))).length
    + drawn.filter((d) => /example\.com/.test(d.documentElement.outerHTML)).length};
for (const fig of $$('.fig[data-state="error"]')) fig.querySelector('[data-act="source"]').click();
r.openAfterClick = open();
return JSON.stringify(r);
