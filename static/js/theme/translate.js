/* Translate button (on posts beside the share icon, on lists in the header): a menu in the theme's style that drives Google Translate's website widget.
   Google's script is loaded on first use, or right away when the reader already chose a language
   (cookie "googtrans"), so every page they open stays translated. */
(function () {
  'use strict';
  var LANGS = [['ar', 'العربية', 'Arabic'], ['bn', 'বাংলা', 'Bengali'], ['zh-CN', '简体中文', 'Chinese (Simplified)'], ['fr', 'Français', 'French'],
    ['de', 'Deutsch', 'German'], ['hi', 'हिन्दी', 'Hindi'], ['id', 'Bahasa Indonesia', 'Indonesian'], ['it', 'Italiano', 'Italian'],
    ['ja', '日本語', 'Japanese'], ['jw', 'Basa Jawa', 'Javanese'], ['ko', '한국어', 'Korean'], ['ms', 'Bahasa Melayu', 'Malay'],
    ['ru', 'Русский', 'Russian'], ['sn', 'chiShona', 'Shona'], ['es', 'Español', 'Spanish'], ['th', 'ไทย', 'Thai'],
    ['tr', 'Türkçe', 'Turkish'], ['vi', 'Tiếng Việt', 'Vietnamese']];
  var PAGE = window.BLOG_LANG || 'en';
  var btn = document.querySelector('.translate-icon, .translate-link'), menu = null, loading = null;

  function current() { var m = document.cookie.match(/(?:^|;\s*)googtrans=\/[^/;]*\/([^;]+)/); return m && m[1] !== PAGE ? m[1] : ''; }
  function setCookie(lang) { // Google also sets it on the parent domains, so clear every variant first
    var parts = location.hostname.split('.'), old = 'googtrans=;path=/;expires=Thu, 01 Jan 1970 00:00:00 GMT';
    document.cookie = old;
    for (var i = 0; i < parts.length - 1; i++) { var d = parts.slice(i).join('.'); document.cookie = old + ';domain=' + d; document.cookie = old + ';domain=.' + d; }
    if (lang) document.cookie = 'googtrans=/' + PAGE + '/' + lang + ';path=/';
  }
  function until(test, ms) {
    return new Promise(function (ok, no) {
      var t0 = Date.now();
      (function poll() { var v = test(); if (v) ok(v); else if (Date.now() - t0 > ms) no(new Error('timeout')); else setTimeout(poll, 100); })();
    });
  }
  function combo() { var s = document.querySelector('select.goog-te-combo'); return s && s.options.length > 1 ? s : null; }
  function load() {
    if (loading) return loading;
    var host = document.createElement('div');
    host.id = 'google_translate_element'; host.className = 'notranslate';
    document.body.appendChild(host);
    loading = new Promise(function (ok, no) {
      window.googleTranslateElementInit = function () {
        new google.translate.TranslateElement({ pageLanguage: PAGE, includedLanguages: PAGE + ',' + LANGS.map(function (l) { return l[0]; }).join(','), autoDisplay: false }, host.id);
        until(combo, 10000).then(ok, no);
      };
      var s = document.createElement('script');
      s.src = 'https://translate.google.com/translate_a/element.js?cb=googleTranslateElementInit';
      s.onerror = function () { no(new Error('blocked')); };
      document.head.appendChild(s);
    });
    loading.catch(function () { loading = null; host.remove(); });
    return loading;
  }
  function translated() { return /translated-(ltr|rtl)/.test(document.documentElement.className); }
  function pick(lang) {
    close();
    if (lang === current() && (!lang || translated())) return;
    if (!lang) { setCookie(''); location.reload(); return; }
    btn.classList.add('busy');
    load().then(function (sel) {
      sel = combo() || sel;
      var go = function () { sel.value = lang; sel.dispatchEvent(new Event('change', { bubbles: true })); };
      // a change made while Google's engine is still starting is ignored: ask again until it answers
      var was = document.documentElement.lang, n = 0;
      go();
      return until(function () {
        if (translated() && document.documentElement.lang !== was) return true;
        if (++n % 8 === 0) { var c = combo(); if (c && !document.querySelector('.VIpgJd-ZVi9od-aZ2wEe-wOHMyf-ti6hGc')) { sel = c; go(); } }
        return false;
      }, 20000);
    }).then(function () { btn.classList.remove('busy'); setCookie(lang); }, function () {
      btn.classList.remove('busy'); setCookie('');
      open('Could not reach Google Translate. Check your connection or ad blocker and try again.');
    });
  }
  function close() {
    if (!menu) return;
    menu.remove(); menu = null; btn.setAttribute('aria-expanded', 'false');
    document.removeEventListener('click', outside, true); document.removeEventListener('keydown', keys, true); window.removeEventListener('resize', close);
  }
  function outside(e) { if (menu && !menu.contains(e.target) && !btn.contains(e.target)) close(); }
  function keys(e) {
    if (!menu) return;
    if (e.key === 'Escape') { close(); btn.focus(); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    var all = [].slice.call(menu.querySelectorAll('button')), i = all.indexOf(document.activeElement);
    all[(i + (e.key === 'ArrowDown' ? 1 : all.length - 1)) % all.length].focus();
  }
  function open(error) {
    close();
    var now = current();
    menu = document.createElement('div');
    menu.className = 'tr-menu notranslate'; menu.setAttribute('translate', 'no'); menu.setAttribute('role', 'menu'); menu.setAttribute('aria-label', 'Translate this page');
    if (error) { var p = document.createElement('p'); p.textContent = error; menu.appendChild(p); }
    [['', (LANGS.filter(function (l) { return l[0] === PAGE; })[0] || [0, 'English'])[1], 'Original']].concat(LANGS.filter(function (l) { return l[0] !== PAGE; }), PAGE === 'en' ? [] : [['en', 'English', 'English']]).forEach(function (l) {
      var b = document.createElement('button');
      b.type = 'button'; b.setAttribute('role', 'menuitemradio'); b.setAttribute('aria-checked', String(l[0] === now));
      b.innerHTML = '<svg viewBox="0 -960 960 960" aria-hidden="true"><path d="m382-339.38 345.54-345.54q8.92-8.93 20.88-9.12 11.96-.19 21.27 9.12 9.31 9.31 9.31 21.38 0 12.08-9.31 21.39l-362.38 363q-10.85 10.84-25.31 10.84-14.46 0-25.31-10.84l-167-167q-8.92-8.93-8.8-21.2.11-12.26 9.42-21.57t21.38-9.31q12.08 0 21.39 9.31L382-339.38Z"/></svg><span></span><small></small>';
      b.children[1].textContent = l[1]; b.children[2].textContent = l[2];
      b.onclick = function () { pick(l[0]); };
      menu.appendChild(b);
    });
    var f = document.createElement('div'); f.className = 'tr-foot'; f.textContent = 'Powered by Google Translate'; menu.appendChild(f);
    document.body.appendChild(menu);
    var r = btn.getBoundingClientRect(), w = menu.offsetWidth, vw = document.documentElement.clientWidth, base = document.body.getBoundingClientRect();
    var left = Math.max(16, Math.min(r.left + r.width / 2 - w / 2, vw - w - 16));
    var bar = btn.closest('.header');
    if (bar && getComputedStyle(bar).position === 'fixed' && getComputedStyle(document.body).transform === 'none') { menu.style.position = 'fixed'; base = { left: 0, top: 0 }; }
    menu.style.left = left - base.left + 'px';
    menu.style.top = (bar ? bar.getBoundingClientRect().bottom + 8 : r.bottom + 10) - base.top + 'px';
    menu.style.transformOrigin = r.left + r.width / 2 - left + 'px 0';
    btn.setAttribute('aria-expanded', 'true');
    var sel = menu.querySelector('[aria-checked=true]'); if (sel) menu.scrollTop = sel.offsetTop - 60;
    document.addEventListener('click', outside, true); document.addEventListener('keydown', keys, true); window.addEventListener('resize', close);
  }
  if (btn) btn.addEventListener('click', function () { if (menu) close(); else open(); });
  if (current()) load().catch(function () {});
})();
