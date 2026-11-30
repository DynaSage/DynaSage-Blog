/* Read a post aloud with the browser's own voices. The text is spoken paragraph by paragraph: long
   texts in one piece stop after a while in Chrome. Pausing keeps the place. */
(function () {
  var btn = document.getElementById('readButton'), again = document.getElementById('reloadButton'), body = document.getElementById('post-body');
  if (!btn || !body) return;
  if (!('speechSynthesis' in window) || !window.SpeechSynthesisUtterance) { btn.parentNode.style.display = 'none'; return; }
  var S = window.speechSynthesis, queue = [], at = 0, run = 0, state = 'idle';
  var ICONS = { play: '<svg viewBox="0 -960 960 960" aria-hidden="true"><path d="M340-302.23v-355.54q0-15.84 10.85-26 10.84-10.15 25.31-10.15 4.61 0 9.53 1.31 4.93 1.3 9.54 3.92l279.84 178.15q8.24 5.62 12.35 13.46 4.12 7.85 4.12 17.08 0 9.23-4.12 17.08-4.11 7.84-12.35 13.46L395.23-271.31q-4.61 2.62-9.54 3.92-4.92 1.31-9.53 1.31-14.47 0-25.31-10.15-10.85-10.16-10.85-26ZM400-480Zm0 134 210.77-134L400-614v268Z"/></svg>', pause: '<svg viewBox="0 -960 960 960" aria-hidden="true"><path d="M590-220q-24.54 0-42.27-17.73Q530-255.46 530-280v-400q0-24.54 17.73-42.27Q565.46-740 590-740h90q24.54 0 42.27 17.73Q740-704.54 740-680v400q0 24.54-17.73 42.27Q704.54-220 680-220h-90Zm-310 0q-24.54 0-42.27-17.73Q220-255.46 220-280v-400q0-24.54 17.73-42.27Q255.46-740 280-740h90q24.54 0 42.27 17.73Q430-704.54 430-680v400q0 24.54-17.73 42.27Q394.54-220 370-220h-90Zm310-60h90v-400h-90v400Zm-310 0h90v-400h-90v400Zm0-400v400-400Zm310 0v400-400Z"/></svg>', idle: btn.querySelector('.ra-i').innerHTML };
  var TEXT = { idle: ['Listen', 'Listen to this article', 'idle'], playing: ['Pause', 'Pause reading', 'pause'], paused: ['Resume', 'Resume reading', 'play'] };

  function text() {
    var out = [], title = document.querySelector('h1.post-title');
    if (title) out.push(title.innerText.trim());
    var el = document.createTreeWalker(body, NodeFilter.SHOW_ELEMENT, { acceptNode: function (n) {
      if (/^(SCRIPT|STYLE|NOSCRIPT|IFRAME|TABLE|PRE|FORM|SVG)$/i.test(n.tagName) || n.hidden) return NodeFilter.FILTER_REJECT;
      return /^(P|LI|H[1-6]|BLOCKQUOTE|FIGCAPTION|DT|DD)$/.test(n.tagName) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
    } }), n;
    while ((n = el.nextNode())) { if (n.querySelector('p,li')) continue; var t = n.innerText.replace(/\s+/g, ' ').trim(); if (t) out.push(t); }
    if (out.join(' ').length < body.innerText.length * .5) { // posts without paragraph tags
      out = out.slice(0, title ? 1 : 0).concat(body.innerText.split(/\n+/).map(function (s) { return s.trim(); }).filter(Boolean));
    }
    // at most about 200 characters at a time, cut at sentence ends
    var parts = [];
    out.forEach(function (p) { (p.match(/[^.!?\u0964\u3002]+[.!?\u0964\u3002]*\s*|.+/g) || [p]).reduce(function (cur, s, i, a) {
      if (cur && (cur + s).length > 200) { parts.push(cur); cur = ''; }
      cur += s;
      if (i === a.length - 1) parts.push(cur);
      return cur;
    }, ''); });
    return parts;
  }
  function set(s) {
    state = s; var t = TEXT[s];
    btn.querySelector('.ra-i').innerHTML = ICONS[t[2]]; btn.querySelector('.ra-t').textContent = t[0];
    btn.setAttribute('aria-label', t[1]); btn.title = t[1]; btn.classList.toggle('on', s === 'playing');
    again.hidden = s === 'idle';
  }
  function speak(id) {
    if (id !== run) return;
    if (at >= queue.length) { at = 0; set('idle'); return; }
    var u = new SpeechSynthesisUtterance(queue[at]);
    u.lang = document.documentElement.lang || 'en';
    u.onend = function () { if (id === run && state === 'playing') { at++; speak(id); } };
    u.onerror = function (e) { if (id === run && e.error !== 'interrupted' && e.error !== 'canceled') set(at ? 'paused' : 'idle'); };
    window.__ra = u; // keep a reference: Chrome drops the events of collected utterances
    S.speak(u);
  }
  function start(from) { run++; S.cancel(); if (from === 0 || !queue.length) queue = text(); at = from; set('playing'); speak(run); }
  btn.addEventListener('click', function () {
    if (state === 'playing') { run++; S.cancel(); set('paused'); } // resumes at the same sentence group
    else start(state === 'paused' ? at : 0);
  });
  again.addEventListener('click', function () { start(0); });
  window.addEventListener('pagehide', function () { run++; S.cancel(); });
})();
