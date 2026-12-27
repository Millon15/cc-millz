await settled();
const r = {state: $('.fig').dataset.state, img: $('.fig img') && [$('.fig img').naturalWidth, $('.fig img').naturalHeight], alt: $('.fig img')?.alt,
  openForCard: !$('.fig-src').classList.contains('folded'), cardAfterRow13: row(13).nextElementSibling.className, error: $('#error').textContent};
row(10).querySelector('.fig-view').click(); type('note on the figure');
row(14).click(); type('note on line 14');
r.notes = $$('[data-note]').map((n) => n.dataset.note);
$('[data-act="source"]').click(); r.staysOpen = !$('.fig-src').classList.contains('folded');
return JSON.stringify(r);
