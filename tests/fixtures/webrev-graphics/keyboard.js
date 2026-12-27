await settled();
const r = {states: $$('.fig').map((f) => f.dataset.ls + ':' + f.dataset.kind + ':' + f.dataset.state), errors: $$('.fig-error').map((e) => e.textContent), ascii: $$('pre.code:not(.fig-src)').length};
r.navVisible = $$('.g').filter((g) => !g.hidden).length + '/' + $$('.g').length;
key('End'); r.end = curLine();
key('Enter'); r.editorAfterEnd = !!$('.editor'); type('on the last figure'); r.noteOn = $$('[data-note]').map((n) => n.dataset.note);
key('k'); r.k1 = curLine(); key('k'); r.k2 = curLine(); key('j'); r.j = curLine();
key('Home'); r.home = curLine();
const walked = [curLine()];
for (let i = 0; i < 14; i++) { key('j'); walked.push(curLine()); }
r.walked = walked.join(' ');
window.scrollTo(0, document.documentElement.scrollHeight); key('PageDown'); r.pageDown = curLine();
const last = $$('.fig').at(-1), btn = last.querySelector('[data-act="source"]'), src = $$('.fig-src').at(-1);
btn.click(); key('End'); r.openEnd = curLine();
key('Enter'); $('.editor textarea').value = 'draft'; btn.click(); r.draftStays = !!$('.editor') && !src.classList.contains('folded');
$$('.editor button').find((b) => /cancel/i.test(b.textContent)).click(); btn.click();
r.foldedBack = src.classList.contains('folded'); r.curAfterFold = curLine();
return JSON.stringify(r);
