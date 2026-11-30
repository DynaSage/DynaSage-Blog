
window.onscroll = function() {
    myFunction()
};
function myFunction(){
    var winScroll = document.body.scrollTop || document.documentElement.scrollTop;
    var height = document.documentElement.scrollHeight - document.documentElement.clientHeight;
    var scrolled = (winScroll / height) * 100;
    document.getElementById("myBar").style.width = scrolled + "%";
}

/* Install: shown when it can be used. Browsers that can install the blog say so (beforeinstallprompt); iPhones and iPads
   have no such event, there it explains the way. Hidden in the installed app. */
(function () {
    var link = document.getElementById('installApp'), item = link && link.closest('li'), offer = null;
    if (!item) return;
    var installed = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
    var ios = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    function show(on) { item.style.display = on ? '' : 'none'; }
    link.setAttribute('role', 'button'); link.tabIndex = 0; link.style.cursor = 'pointer';
    show(ios && !installed);
    window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); offer = e; show(true); });
    window.addEventListener('appinstalled', function () { offer = null; show(false); });
    function install() {
        if (offer) {
            var o = offer; offer = null; show(false); /* an offer can be used once; the browser sends another if it was declined */
            o.prompt();
        } else if (ios) {
            var t = document.getElementById('toastNotif');
            if (t) { t.innerHTML = ''; var s = document.createElement('span'); s.style.animationDuration = '6s'; s.textContent = 'Tap Share, then "Add to Home Screen"'; t.appendChild(s); }
        }
    }
    link.addEventListener('click', install);
    link.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); install(); } });
})();
