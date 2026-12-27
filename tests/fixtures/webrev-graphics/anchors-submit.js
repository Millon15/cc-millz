await settled();
const r = {notes: $$('[data-note]').map((n) => [n.dataset.note, n.textContent]), noteAfterFig: row(10).nextElementSibling.dataset.note, cardAfterRow13: row(13).nextElementSibling.className};
$$('.agent-note input')[0].click();
window.sent.length = 0; $('#submit-btn').click(); await wait(() => window.sent.length, 'submit');
r.result = JSON.parse(window.sent[0][1].args.value);
return JSON.stringify(r);
