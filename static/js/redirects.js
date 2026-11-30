/* Runs on 404.html. Sends old Blogger URL variants that a static host cannot serve directly to
   the right page. See README "URL preservation". */
(function () {
  var loc = window.location, path = decodeURIComponent(loc.pathname), search = loc.search, hash = loc.hash;
  function go(p) { loc.replace(p + hash); }

  // 0. Custom redirects (admin → Settings → Custom redirects, static/redirects.json)
  var xhr = new XMLHttpRequest();
  try {
    xhr.open('GET', '/redirects.json', false); xhr.send();
    if (xhr.status === 200) {
      var list = JSON.parse(xhr.responseText);
      for (var r = 0; r < list.length; r++) {
        if (list[r].from === path || list[r].from === loc.pathname || list[r].from.replace(/\/$/, '') === path.replace(/\/$/, '')) return go(list[r].to);
      }
    }
  } catch (e) {}

  // 1. Post URLs with a trailing slash or without .html: /2025/02/slug.html/ , /2025/02/slug/
  var m = path.match(/^\/(\d{4})\/(\d{2})\/([^\/]+?)(\.html)?\/?$/);
  if (m && (m[4] === undefined || /\/$/.test(path))) return go('/' + m[1] + '/' + m[2] + '/' + m[3] + '.html');
  // Static pages: /p/about/ , /p/about
  m = path.match(/^\/p\/([^\/]+?)(\.html)?\/?$/);
  if (m && (m[2] === undefined || /\/$/.test(path))) return go('/p/' + m[1] + '.html');

  // 2. Label names that cannot be file names (/, :, ?, ", ...) live at /search/label/_/<id>/
  m = loc.pathname.match(/^\/search\/label\/(.+?)\/?$/);
  if (m) {
    var name = decodeURIComponent(m[1].replace(/\+/g, '%20'));
    fetch('/label-redirects.json').then(function (r) { return r.json(); }).then(function (map) {
      if (map[name]) return go(map[name]);
      // case-insensitive match (Blogger label search ignored case)
      for (var k in map) if (k.toLowerCase() === name.toLowerCase()) return go(map[k]);
      return fetch('/labels.json').then(function (r) { return r.json(); }).then(function (list) {
        for (var i = 0; i < list.length; i++) if (list[i][0].toLowerCase() === name.toLowerCase()) return go(list[i][1]);
      });
    });
    return;
  }

  // 3. Blogger feed variants
  if (/^\/feeds\/posts\/(default|summary)\/?$/.test(path) || /^\/feeds\/\d+\/posts\/default/.test(path)) return go('/atom.xml');
  if (/^\/feeds\//.test(path)) return go('/atom.xml');

  // 4. /search/label/ (no name) and other /search sub paths
  if (/^\/search\/?/.test(path)) return go('/search/' + search);
})();
