const wait = async (test, what) => { for (let i = 0; i < 100; i++) { if (test()) return; await new Promise((r) => setTimeout(r, 50)); } throw new Error('waited for ' + what); };
const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
const key = (k, o = {}) => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', {key: k, bubbles: true, cancelable: true, ...o}));
const curLine = () => { const g = $('.g.cur'); return g ? g.querySelector('.num').textContent : null; };
const row = (n) => $('[data-ls="' + n + '"]');
const type = (text) => { const ta = $('.editor textarea'); ta.value = text; ta.dispatchEvent(new Event('input', {bubbles: true})); ta.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', metaKey: true, bubbles: true, cancelable: true})); };
const settled = () => wait(() => $$('.fig').every((f) => f.dataset.state !== 'waiting'), 'figures');
