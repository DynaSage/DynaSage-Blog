/* Image lightbox (Settings -> Image lightbox): a click on a post image shows it over the post.
   Images that link somewhere else keep their link; small images (icons, badges) are left alone. */
(function () {
  var body = document.getElementById('post-body'); if (!body) return;
  var imgs = [], box = null, at = 0;
  function big(i) { return i.naturalWidth >= 200 && i.naturalHeight >= 120; }
  function linked(i) { var a = i.closest('a[href]'); return a && !/\.(jpe?g|png|gif|webp|avif)([?#]|$)/i.test(a.getAttribute('href')); }
  function show(n) {
    at = (n + imgs.length) % imgs.length;
    var a = imgs[at].closest('a[href]'), im = box.querySelector('img');
    im.referrerPolicy = 'no-referrer';
    im.src = a && !linked(imgs[at]) ? a.href : (imgs[at].currentSrc || imgs[at].src);
    im.alt = imgs[at].alt || '';
    box.classList.toggle('one', imgs.length < 2);
  }
  function close() { if (!box) return; box.remove(); box = null; document.removeEventListener('keydown', keys); document.documentElement.style.overflow = ''; }
  function keys(e) { if (e.key === 'Escape') close(); else if (e.key === 'ArrowRight') show(at + 1); else if (e.key === 'ArrowLeft') show(at - 1); }
  function open(i) {
    imgs = [].filter.call(body.querySelectorAll('img'), function (x) { return big(x) && !linked(x); });
    box = document.createElement('div'); box.className = 'lightbox'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Image');
    box.innerHTML = '<img alt=""><button type="button" class="lb-x" aria-label="Close"><svg viewBox="0 -960 960 960" aria-hidden="true"><path d="M480-437.85 277.08-234.92q-8.31 8.3-20.89 8.5-12.57.19-21.27-8.5-8.69-8.7-8.69-21.08 0-12.38 8.69-21.08L437.85-480 234.92-682.92q-8.3-8.31-8.5-20.89-.19-12.57 8.5-21.27 8.7-8.69 21.08-8.69 12.38 0 21.08 8.69L480-522.15l202.92-202.93q8.31-8.3 20.89-8.5 12.57-.19 21.27 8.5 8.69 8.7 8.69 21.08 0 12.38-8.69 21.08L522.15-480l202.93 202.92q8.3 8.31 8.5 20.89.19 12.57-8.5 21.27-8.7 8.69-21.08 8.69-12.38 0-21.08-8.69L480-437.85Z"/></svg></button><button type="button" class="lb-p" aria-label="Previous image"><svg viewBox="0 -960 960 960" aria-hidden="true"><path d="m418.15-480 162.93 162.92q8.3 8.31 8.5 20.89.19 12.57-8.5 21.27-8.7 8.69-21.08 8.69-12.38 0-21.08-8.69L359.15-454.69q-5.61-5.62-7.92-11.85-2.31-6.23-2.31-13.46t2.31-13.46q2.31-6.23 7.92-11.85l179.77-179.77q8.31-8.3 20.89-8.5 12.57-.19 21.27 8.5 8.69 8.7 8.69 21.08 0 12.38-8.69 21.08L418.15-480Z"/></svg></button><button type="button" class="lb-n" aria-label="Next image"><svg viewBox="0 -960 960 960" aria-hidden="true"><path d="M517.85-480 354.92-642.92q-8.3-8.31-8.5-20.89-.19-12.57 8.5-21.27 8.7-8.69 21.08-8.69 12.38 0 21.08 8.69l179.77 179.77q5.61 5.62 7.92 11.85 2.31 6.23 2.31 13.46t-2.31 13.46q-2.31 6.23-7.92 11.85L397.08-274.92q-8.31 8.3-20.89 8.5-12.57.19-21.27-8.5-8.69-8.7-8.69-21.08 0-12.38 8.69-21.08L517.85-480Z"/></svg></button>';
    box.addEventListener('click', function (e) {
      if (e.target.closest('.lb-p')) show(at - 1); else if (e.target.closest('.lb-n')) show(at + 1); else if (e.target.tagName !== 'IMG') close();
    });
    document.body.appendChild(box); document.documentElement.style.overflow = 'hidden'; document.addEventListener('keydown', keys);
    show(imgs.indexOf(i)); box.querySelector('.lb-x').focus();
  }
  body.addEventListener('click', function (e) {
    var i = e.target; if (!i || i.tagName !== 'IMG' || !big(i) || linked(i)) return;
    e.preventDefault(); open(i);
  });
})();
