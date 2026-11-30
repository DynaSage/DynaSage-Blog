/* /search page: Blogger-style search results (?q=) via Pagefind, and old Blogger pager links
   (/search?updated-max=...) mapped to the matching /page/N/. Results are rendered with the
   theme's own article markup so they look like Blogger's search results. */
(function () {
  var params = new URLSearchParams(window.location.search);
  var q = (params.get('q') || '').trim();
  var updatedMax = params.get('updated-max');
  var perPage = 12;

  if (!q && updatedMax) {
    var t = Date.parse(updatedMax.replace(' ', '+'));
    if (!isNaN(t)) {
      fetch('/dates.json').then(function (r) { return r.json(); }).then(function (dates) {
        var newer = 0;
        for (var i = 0; i < dates.length; i++) if (dates[i] * 1000 >= t) newer++;
        var page = Math.floor(newer / perPage) + 1;
        window.location.replace(page <= 1 ? '/' : '/page/' + page + '/');
      });
    }
    return;
  }
  if (!q) return;

  var container = document.querySelector('.blog-posts');
  var heading = document.querySelector('#Blog00 .heading');
  var pager = document.getElementById('blog-pager');
  if (heading) heading.innerHTML = 'Search: <b></b>';
  if (heading) heading.querySelector('b').textContent = q;
  document.title = 'Search: ' + q;
  if (pager) pager.style.display = 'none';
  var input = document.getElementById('search-input');
  if (input) input.value = q;
  container.innerHTML = "<div class='no-posts'>Please wait...</div>";

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  var template = document.getElementById('search-result-template');

  // The search index is served from the media site (site.Params.mediaBase) so it does not count
  // against this site's 1 GB limit; /pagefind/ on this site is the fallback.
  var bases = [];
  var media = template && template.getAttribute('data-media');
  if (media) bases.push(media.replace(/\/?$/, '/') + 'pagefind/');
  bases.push('/pagefind/');
  function loadPagefind(i) {
    return import(bases[i] + 'pagefind.js').then(function (pf) {
      // Result URLs default to the index's own location (the media site); they are pages of this site.
      return pf.options({ baseUrl: '/' }).then(function () { return pf; });
    }).catch(function (e) {
      if (i + 1 < bases.length) return loadPagefind(i + 1);
      throw e;
    });
  }

  loadPagefind(0).then(function (pagefind) {
    return pagefind.search(q).then(function (res) {
      if (!res.results.length) {
        container.innerHTML = "<div class='no-posts'>No posts matching the query: <b>" + esc(q) + "</b></div>";
        return;
      }
      var shown = 0, batch = 20;
      function more() {
        var slice = res.results.slice(shown, shown + batch);
        shown += slice.length;
        return Promise.all(slice.map(function (r) { return r.data(); })).then(function (items) {
          if (shown === slice.length) container.innerHTML = '';
          items.forEach(function (d) {
            var html = template.innerHTML;
            var m = d.meta || {};
            var labels = (m.labels || '').split('|').filter(Boolean).slice(0, 2);
            html = html.replace(/__URL__/g, esc(d.url)).replace(/__TITLE__/g, esc(m.title))
              .replace(/__IMAGE__/g, esc(m.image || 'https://picsum.photos/640/338'))
              .replace(/__SNIPPET__/g, esc((d.excerpt || '').replace(/<[^>]+>/g, '').slice(0, 87)) + '&#8230;')
              .replace(/__DATE__/g, esc(m.date)).replace(/__ISODATE__/g, esc(m.isodate))
              .replace(/__LABELS__/g, labels.map(function (l) {
                return "<a href='/search/label/" + encodeURIComponent(l) + "/' rel='tag'>" + esc(l) + '</a>';
              }).join('\n'));
            container.insertAdjacentHTML('beforeend', html);
          });
          var lazy = container.querySelectorAll('img.lazy[data-src]');
          for (var i = 0; i < lazy.length; i++) { lazy[i].src = lazy[i].getAttribute('data-src'); lazy[i].classList.add('lazyloaded'); }
          var btn = document.getElementById('search-more');
          if (btn) btn.remove();
          if (shown < res.results.length) {
            container.insertAdjacentHTML('afterend', "<div class='blog-pager' id='search-more'><a class='js-load load-more' href='javascript:void(0)'>Load more</a></div>");
            document.querySelector('#search-more a').onclick = more;
          }
        });
      }
      return more();
    });
  }).catch(function () {
    container.innerHTML = "<div class='no-posts'>Search is not available right now.</div>";
  });
})();
