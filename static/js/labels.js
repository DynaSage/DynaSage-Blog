/* Label gadget: Blogger rendered every label into the page. The first 4 are in the HTML and the rest
   are filled in here from /labels.json, using the markup the theme produced (list or cloud). */
(function () {
  var box = document.querySelector('.Label .widget-content'); if (!box) return;
  var cloud = box.classList.contains('cloud-label');
  var holder = box.querySelector(cloud ? '.label-all' : '.label-all ul'); if (!holder) return;
  var freq = box.getAttribute('data-freq') !== 'false', max = +box.getAttribute('data-max') || 1;
  var icon = box.querySelector('.label-name .label-icon'), iconHTML = icon ? icon.outerHTML : '';
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function fill() {
    if (holder.getAttribute('data-filled')) return;
    holder.setAttribute('data-filled', '1');
    fetch('/labels.json').then(function (r) { return r.json(); }).then(function (list) {
      var html = '';
      for (var i = 4; i < list.length; i++) {
        var a = "<a class='label-name' href='" + esc(list[i][1]) + "'><span class='label-title'>" + esc(list[i][0]) + '</span>' +
          (freq ? "<span class='label-count'>" + list[i][2] + '</span>' : '') + (cloud ? '' : iconHTML) + '</a>';
        html += cloud ? "<span class='label-size label-size-" + Math.max(1, Math.ceil(5 * Math.sqrt(list[i][2]) / Math.sqrt(max))) + "'>" + a + '</span>' : '<li>' + a + '</li>';
      }
      holder.innerHTML = html;
    });
  }
  var more = box.querySelector('.label-input');
  if (more) more.addEventListener('change', fill);
  if ('requestIdleCallback' in window) requestIdleCallback(fill); else setTimeout(fill, 2000);
})();
