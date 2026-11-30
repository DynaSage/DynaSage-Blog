/* Disqus under posts. Shortname: Settings -> Disqus shortname. Posts with "Do not allow" comments have none. */
(function () {
  var d = document, box = d.querySelector('#postBottom'), name = window.DISQUS_SHORTNAME;
  if (!name || (box && box.getAttribute('data-comments') === 'off')) {
    var off = d.querySelectorAll('#disqus_thread, .comment-message');
    for (var i = 0; i < off.length; i++) off[i].style.display = 'none';
    return;
  }
  var s = d.createElement('script');
  s.src = 'https://' + name + '.disqus.com/embed.js';
  s.setAttribute('data-timestamp', +new Date());
  (d.head || d.body).appendChild(s);
})();
// Disqus takes its colors from the page only when it loads (m3.css sets them), so it is loaded again whenever the
// mode differs from the one it was loaded in: after a switch, and once it is ready if the switch came while it loaded.
(function () {
  var page = document.querySelector('#mainContent') || document.body, timer, used = null;
  var mode = function () { return page.classList.contains('dark-mode') ? 'dark' : 'light'; };
  var sync = function () {
    if (!window.DISQUS || used === null || used === mode()) return;
    used = mode();
    DISQUS.reset({ reload: true });
  };
  var later = function () { clearTimeout(timer); timer = setTimeout(sync, 450); };
  used = mode(); // the script above has just been asked for; it loads in this mode or is corrected below
  new MutationObserver(later).observe(page, { attributes: true, attributeFilter: ['class'] });
  var tries = 0, wait = setInterval(function () { if (window.DISQUS || ++tries > 60) { clearInterval(wait); later(); } }, 500);
  addEventListener('pageshow', later);
})();
