/* The menu at the left: open unless the reader collapsed it (remembered; set before the first paint in baseof.html).
   On phones the same switch opens the drawer, which always starts closed. */
(function () {
  'use strict';
  var box = document.getElementById('offnav-menu'), menu = document.querySelector('.navigation-menu');
  if (!box) return;
  var wide = window.matchMedia('(min-width:641px)'), timer = 0;
  function set(on) { if (box.checked !== on) { box.checked = on; box.dispatchEvent(new Event('change')); } }
  function wanted() { try { return localStorage.getItem('menu') === 'collapsed'; } catch (e) { return false; } }
  function save() { if (wide.matches) try { localStorage.setItem('menu', box.checked ? 'collapsed' : 'open'); } catch (e) {} }
  box.addEventListener('change', save);
  function fit() { set(wide.matches ? wanted() : false); }
  if (wide.addEventListener) wide.addEventListener('change', fit); else wide.addListener(fit);
  window.addEventListener('pageshow', function (e) { if (e.persisted) fit(); });
  // Tools in the collapsed menu: the menu opens first, then its list folds down
  if (menu) menu.addEventListener('click', function (e) {
    var l = e.target.closest('label.link'), sub = l && l.parentNode.querySelector('.sub-menu');
    if (!sub || !box.checked || !wide.matches) return;
    e.preventDefault();
    sub.checked = false;
    set(false);
    clearTimeout(timer);
    timer = setTimeout(function () { sub.checked = true; }, 260);
  });
})();

/* Back to top (the button at the bottom right on wider screens): it shows once the reader is 500px down
   the page and hides again near the top, like on the agency page. On phones it sits in the bottom bar. */
(function () {
  'use strict';
  var html = document.documentElement, queued = false;
  function check() { queued = false; html.classList.toggle('scrolled', window.pageYOffset > 500); }
  window.addEventListener('scroll', function () { if (!queued) { queued = true; requestAnimationFrame(check); } }, { passive: true });
  check();
})();
