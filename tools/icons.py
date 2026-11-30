"""python3 tools/icons.py   puts the site's icons in one style: Material Symbols Rounded, weight 300 (Google, Apache 2.0)

The outlines come from Google (cached in tools/icons.json). Blog: static/icons.svg and the templates that use it;
admin: static/admin/icons.js. Logos of other companies stay as they are. Safe to run again."""
import hashlib, json, os, re, urllib.request
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
CACHE = R + 'tools/icons.json'
cache = json.load(open(CACHE, encoding='utf8')) if os.path.exists(CACHE) else {}
rd = lambda p: open(R + p, encoding='utf8', newline='').read()


def wr(p, t):
    if not os.path.exists(R + p) or rd(p) != t:
        open(R + p, 'w', encoding='utf8', newline='').write(t); print('changed', p)


def path(name, fill=False):
    k = name + ('+' if fill else '')
    if k not in cache:
        u = 'https://fonts.gstatic.com/s/i/short-term/release/materialsymbolsrounded/%s/wght300%s/24px.svg' % (name, 'fill1' if fill else '')
        svg = urllib.request.urlopen(u, timeout=30).read().decode()
        cache[k] = re.search(r'<path d="([^"]+)"', svg)[1]
    return cache[k]


# Google's search icon has a small lens and a long handle: ours, in the same weight, a larger lens and a shorter handle
cache['light_mode'] = 'M320 -480a160 160 0 1 1 320 0a160 160 0 1 1 -320 0ZM380 -480a100 100 0 1 0 200 0a100 100 0 1 0 -200 0ZM716 -510L786 -510A30 30 0 0 1 786 -450L716 -450A30 30 0 0 1 716 -510ZM668.1 -334.3L717.6 -284.8A30 30 0 0 1 675.2 -242.4L625.7 -291.9A30 30 0 0 1 668.1 -334.3ZM510 -244L510 -174A30 30 0 0 1 450 -174L450 -244A30 30 0 0 1 510 -244ZM334.3 -291.9L284.8 -242.4A30 30 0 0 1 242.4 -284.8L291.9 -334.3A30 30 0 0 1 334.3 -291.9ZM244 -450L174 -450A30 30 0 0 1 174 -510L244 -510A30 30 0 0 1 244 -450ZM291.9 -625.7L242.4 -675.2A30 30 0 0 1 284.8 -717.6L334.3 -668.1A30 30 0 0 1 291.9 -625.7ZM450 -716L450 -786A30 30 0 0 1 510 -786L510 -716A30 30 0 0 1 450 -716ZM625.7 -668.1L675.2 -717.6A30 30 0 0 1 717.6 -675.2L668.1 -625.7A30 30 0 0 1 625.7 -668.1Z'  # ours: as large as the moon, in the same weight (Google's reaches the edge, and is thin when made smaller)
cache['search'] = 'M140 -514 a306 306 0 1 1 612 0 a306 306 0 1 1 -612 0ZM200 -514 a246 246 0 1 0 492 0 a246 246 0 1 0 -492 0ZM662.37 -340.05 L797.21 -205.21 A30 30 0 0 1 754.79 -162.79 L619.95 -297.63 A30 30 0 0 1 662.37 -340.05Z'

# ---- blog: the theme's own icons (ids in the sprite) and their replacements
OLD = {'i09f05cff': 'bookmark', 'i13bb4685': 'close', 'i16ffbcb0': 'search', 'i229540f6': 'keyboard_double_arrow_up', 'i22c391f6': 'keyboard_arrow_down',
       'i2b7eec64': 'chat_bubble', 'i2ee1a764': 'shield', 'i31506bbf': 'home', 'i4a0580a0': 'person', 'i4f7db9ac': 'sticky_note_2', 'i5447d890': 'search',
       'i724bd475': 'download', 'i896cad22': 'info', 'i8aae039d': 'check_circle+', 'i9801fe30': 'mail', 'ib5fc4b4b': 'cookie', 'id7d9fa9c': 'folder',
       'idbd60a94': 'format_size', 'ief8d0fa1': 'person', 'if1b98e74': 'content_copy', 'if9eb0be0': 'lock'}
p_ = lambda n: path(n.rstrip('+'), n.endswith('+'))
sid = lambda n: 'm-' + n.rstrip('+').replace('_', '-') + ('-f' if n.endswith('+') else '')
# Google's icons have an empty margin; on the blog it is trimmed so they are as big as the theme's were (arrows more, the cross not).
# In the sprite itself: a symbol is cut off at the size of the viewBox, counted from 0. (where the visible square starts, its size)
CROP = {'close': (0, 960), 'translate': (40, 880), 'keyboard_arrow_down': (200, 560), 'keyboard_double_arrow_up': (130, 700)}
crop = lambda n: CROP.get(n, (80, 800))
box = lambda n='': '0 0 %d %d' % (crop(n)[1], crop(n)[1])
move = lambda n='': 'translate(%d %d)' % (-crop(n)[0], 960 - crop(n)[0])
BOX = box()
VB = re.compile(r"viewbox=(['\"])[^'\"]*\1", re.I)


def attrs(a, n=''):
    a = re.sub(r"(class='[^']*?)\s*\bline'", r"\1'", VB.sub("viewBox='%s'" % box(n), a)).replace(" class=''", '')
    return re.sub(r"\s+fill='(?:#000000|#e3e3e3)'", '', a)


use = lambda a, n: "<svg%s><use href='/icons.svg?v=0#%s'></use></svg>" % (attrs(a, n), sid(n))
inline = lambda n, cls='', fill='': "<path%s%s d='%s' transform='%s'></path>" % (" class='%s'" % cls if cls else '', " fill='%s'" % fill if fill else '', n, move())
# drawn in the templates themselves: what they start with -> icon
DRAWN = [("<polyline points='10 18 4 12 10 6'", 'chevron_left'), ("<polyline points='14 6 20 12 14 18'", 'chevron_right'), ("<polyline points='6 9 12 15 18 9'", 'keyboard_arrow_down'),
         ("<polyline points='15 14 20 9 15 4'", 'reply'), ("<path d='M440-280h80v-160h160v-80H520", 'add_circle'), ("<path d='M680-80q-50 0-85-35t-35-85q0-6 3-28", 'share')]


def svg(m):
    a, body = m[1], m[2]
    if '-80 -80 960 960' in a: return m[0]  # with Google's margin, as on the landing page
    again = re.search(r'#(m-[\w-]+)', body)
    if again and again[1] in SID: return use(a, SID[again[1]])
    if 'dark-mode-toggle' in a:
        return "<svg%s><g class='svg-1'>%s</g><g class='svg-2'>%s</g></svg>" % (attrs(a), inline(p_('dark_mode'), fill='#48525c'), inline(p_('light_mode'), fill='currentColor'))
    if "class='svg-c'" in body:
        a = VB.sub("viewBox='%s'" % BOX, a); body = re.sub(r'translate\(-?\d+ \d+\)', move(), body) if 'stroke' not in body else body
    u = re.search(r"#(i[0-9a-f]{8})'", body)
    if u:
        return use(a, OLD[u[1]]) if u[1] in OLD else m[0]
    for s, n in DRAWN:
        if body.strip().startswith(s): return use(a, n)
    if "class='svg-c'" in body and '9.76996262e-15' in body:
        return "<svg%s>%s</svg>" % (attrs(a), GRID)
    return '<svg%s>%s</svg>' % (a, body)


def grid():
    # the outlines inside grid_view (each closed, so the next relative start counts from the last start), sorted into the four squares
    x = y = 0; out = {}
    for c, dx, dy, rest in re.findall(r'([Mm])(-?[\d.]+)[ ,]?(-?[\d.]+)([^Mm]*)', p_('grid_view')):
        assert rest.rstrip().lower().endswith('z')
        x, y = (float(dx), float(dy)) if c == 'M' else (x + float(dx), y + float(dy))
        out.setdefault((x > 480, y > -480), []).append('M%g %g%s' % (x, y, rest))
    if len(out) != 4: raise SystemExit('grid_view changed: %s' % list(out))
    return inline(''.join(s for k, v in out.items() if k != (False, False) for s in v)) + inline(''.join(out[(False, False)]), 'svg-c')


SID = {sid(n): n for n in list(OLD.values()) + [n for _, n in DRAWN] + ['translate']}
GRID = grid()
FILES = ['layouts/_partials/blogger/' + f for f in sorted(os.listdir(R + 'layouts/_partials/blogger')) if f.endswith('.html')] + ['snippets/widget-HTML5.html']
T = {f: re.sub(r'(?s)<svg\b([^>]*)>((?:(?!<svg\b).)*?)</svg>', svg, rd(f)) for f in FILES}
# carousel arrows
f = 'snippets/widget-HTML002.html'; T[f] = re.sub(r"viewBox='(?:0 0 960 960|80 80 800 800)'", "viewBox='%s'" % BOX, rd(f))
for ch, n in (('&#10094;', 'chevron_left'), ('&#10095;', 'chevron_right')):
    T[f] = T[f].replace('<span>%s</span>' % ch, "<span><svg viewBox='%s' aria-hidden='true'><use href='/icons.svg?v=0#%s'></use></svg></span>" % (BOX, sid(n)))
# read aloud and translate
RA = {'M320-200v-560l440 280-440 280Z': 'play_arrow', 'M560-200v-560h160v560H560Zm-320 0v-560h160v560H240Z': 'pause', 'M382-240 154-468l57-57 171 171 367-367 57 57-424 424Z': 'check'}
for f in ('static/js/theme/read-aloud.js', 'static/js/theme/translate.js'):
    T[f] = rd(f)
    for d, n in RA.items(): T[f] = T[f].replace('d="%s"' % d, 'd="%s"' % p_(n))
f = 'layouts/_partials/blogger/read-aloud.html'
ds = re.findall(r"<path d='([^']+)'/>", T[f]); assert len(ds) == 2
T[f] = T[f].replace(ds[0], p_('replay')).replace(ds[1], p_('headphones'))
# lightbox
f = 'static/js/lightbox.js'; T[f] = rd(f)
for ch, n in (('&#10005;', 'close'), ('&#10094;', 'chevron_left'), ('&#10095;', 'chevron_right')):
    T[f] = T[f].replace('>%s<' % ch, '><svg viewBox="0 -960 960 960" aria-hidden="true"><path d="%s"/></svg><' % p_(n))

# images in the stylesheets: the translate button (its two colors stay), the download button; the "share" icon of a post
f = 'static/css/theme-extra.css'; T[f] = re.sub(r"viewBox='0 0 24 24' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M20,5H10\.88[^']*'", lambda m: "viewBox='0 -960 960 960' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='" + p_('translate') + "'", rd(f))
f = 'static/css/skin.css'; T[f] = re.sub(r"(\.m-icon\.download\{background-image:url\(')data:image/svg\+xml,<svg .*?</svg>('\)\})", lambda m: m[1] + 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -960 960 960" fill="%23161617"><path d="' + p_('download') + '"/></svg>' + m[2], rd(f))

# the sprite: the logos and what the pages use
spr = dict(re.findall(r"(?s)<symbol id='([^']+)'>(.*?)</symbol>", rd('static/icons.svg')))
# the share sheet: bare logos and two filled symbols, fitted to the same size and centered (tools/share-icons.json)
SHARE = json.load(open(R + 'tools/share-icons.json', encoding='utf8')); f = 'layouts/_partials/blogger/post.html'
for k, label in (('twitter', 'Twitter'), ('telegram', 'Telegram'), ('pinterest', 'Pinterest'), ('linkedin', 'Linkedin'), ('tumblr', 'Tumblr'), ('line', 'Line'), ('email', 'Email'), ('copy', 'Copy link')):
    T[f], n = re.subn(r"<svg[^>]*><use[^>]*></use></svg><span>%s</span>" % label, "<svg class='sh-%s' viewBox='0 0 100 100' xmlns='http://www.w3.org/2000/svg'><use href='/icons.svg?v=0#share-%s'></use></svg><span>%s</span>" % (k, k, label), T[f]); assert n == 1, label
T[f] = T[f].replace('#i30718831', '#i7f464085')  # Facebook: the f alone, as everywhere else
alltext = ''.join(T.values()); want = set(re.findall(r"icons\.svg\?v=\w+#([\w-]+)", alltext))
names = SID
new = {k: spr[k] for k in want if k in spr and not k.startswith(('m-', 'share-'))}
new.update({k: "<path d='%s' transform='%s'/>" % (s['d'], s['t']) for k, s in SHARE.items()})
for k in want - set(new): new[k] = "<path d='%s' transform='%s'/>" % (p_(names[k]), move(names[k]))
out = "<svg xmlns='http://www.w3.org/2000/svg'>" + ''.join("<symbol id='%s'>%s</symbol>" % (k, new[k]) for k in sorted(new)) + '</svg>\n'
v = hashlib.sha1(out.encode()).hexdigest()[:8]
wr('static/icons.svg', out)
f = 'snippets/foot-common.html'; T[f] = re.sub(r'translate\.js\?v=\w+', 'translate.js?v=' + hashlib.md5(T['static/js/theme/translate.js'].encode()).hexdigest()[:8], rd(f))
f = 'snippets/head-2.html'; T[f] = re.sub(r'theme-extra\.css\?v=\w+', 'theme-extra.css?v=' + hashlib.md5(T['static/css/theme-extra.css'].encode()).hexdigest()[:8], rd(f))
for f, t in T.items(): wr(f, re.sub(r'icons\.svg\?v=\w+#', 'icons.svg?v=%s#' % v, t))

# ---- admin: same names as before
AL = {'help_outline': 'help', 'o_help_outline': 'help', 'o_chat_bubble_outline': 'chat_bubble', 'o_info': 'info', 'error_outline': 'error', 'insert_emoticon': 'mood', 'remove_red_eye': 'visibility', 'done': 'check', 'people': 'group'}
t = rd('static/admin/icons.js'); MI = json.loads(re.search(r'const MI = (\{.*?\});', t, re.S)[1])
for k in ('dark_mode', 'light_mode'): MI.setdefault(k, '')
MI = {k: '<path d="%s"/>' % path(AL.get(k, k), k in ('check_box', 'indeterminate_check_box')) for k in MI}
NAV = re.findall(r"\['\w+', '[^']+', '(\w+)'", re.search(r'(?s)const NAV = \[(.*?)\];', rd('static/admin/admin.js'))[1])  # the menu: filled for the open page
# the arrow of drop-downs
f = 'static/admin/admin.css'; c = rd(f)
c = re.sub(r"viewBox='[^']*'%3E%3Cpath fill='%239aa0a6' d='[^']*'", lambda m: "viewBox='0 -960 960 960'%3E%3Cpath fill='%239aa0a6' d='" + path('arrow_drop_down') + "'", c); wr(f, c)
MF = {k: '<path d="%s"/>' % path(AL.get(k, k), True) for k in MI if k in NAV}
t = re.sub(r'(?s)/\*.*?\*/', '/* Material Symbols (Rounded, weight 300, Apache License 2.0), Google\'s icon set from https://fonts.google.com/icons.\n   Keys keep the names used across the admin; MF holds the filled ones, for what is selected. Written by tools/icons.py. */', t, count=1)
t = re.sub(r'(?s)const MI = \{.*?\};(?:\nconst MF = \{.*?\};)?', lambda m: 'const MI = %s;\nconst MF = %s;' % (json.dumps(MI, separators=(',', ':')), json.dumps(MF, separators=(',', ':'))), t, count=1)
wr('static/admin/icons.js', t)
json.dump(cache, open(CACHE, 'w', encoding='utf8'), indent=0, sort_keys=True)
print(len(new), 'in the sprite,', len(MI), 'in the admin')
