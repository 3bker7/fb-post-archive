import json, re, os, hashlib, urllib.request

BASE = '/downloads/fb-post-archive'
items = json.load(open('/tmp/final.json'))['items']
info = json.load(open('/tmp/postinfo.json'))

POST_TEXT = info['postText'].strip()
COUNTS = info['counts']
DATE = info['dateStr']
TIME = info['timeStr']
POST_AVATAR = info['avatar']

LBL = re.compile(r"^(Comment|Reply) by (.*?)(?: to (.*?)'s (?:comment|reply))? (?:about )?(?:\d+|an?) (?:second|minute|hour|day|week|month|year)s? ago$")

comments = []
for it in items[1:]:
    m = LBL.match(it['label'].strip())
    if m:
        kind, author, parent_author = m.group(1), m.group(2), m.group(3)
    else:
        kind, author, parent_author = 'Comment', it['label'].split(' by ')[-1], None
    comments.append({
        'i': it['i'], 'kind': kind, 'author': author, 'parent_author': parent_author,
        'time': it['time'], 'reactions': it['reactions'], 'body': it['body'],
        'avatar': it['avatar'], 'is_author': it['isAuthor'], 'media': [],
    })

# attach comment media from postinfo.commentMedia
for c in comments:
    c['media'] = info['commentMedia'].get(str(c['i']), [])

# thread them: reply -> nearest preceding item whose author == parent_author
by_index = {c['i']: c for c in comments}
for c in comments:
    c['parent'] = None
    if c['kind'] == 'Reply' and c['parent_author']:
        for prev in reversed(comments[:comments.index(c)]):
            if prev['author'] == c['parent_author']:
                c['parent'] = prev['i']
                break

# depth
for c in comments:
    d, p = 1, c['parent']
    while p is not None:
        d += 1
        p = by_index[p]['parent']
    c['depth'] = min(d, 3)

# ---------- download images ----------
def fetch(url, path):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=25) as r:
            data = r.read()
        if len(data) < 200:
            return False
        open(path, 'wb').write(data)
        return True
    except Exception as e:
        print('  fail', e)
        return False

cache = {}
def avatar_file(url):
    if not url:
        return None
    if url in cache:
        return cache[url]
    name = hashlib.md5(url.encode()).hexdigest()[:12] + '.jpg'
    rel = 'assets/avatars/' + name
    path = os.path.join(BASE, rel)
    ok = os.path.exists(path) or fetch(url, path)
    cache[url] = rel if ok else None
    return cache[url]

post_av = avatar_file(POST_AVATAR)
media_files = {}
for c in comments:
    files = []
    for k, u in enumerate(c['media']):
        key = (c['i'], k)
        ext = '.png' if '.png' in u else '.jpg'
        rel = 'assets/media/c%d_%d%s' % (c['i'], k, ext)
        path = os.path.join(BASE, rel)
        if os.path.exists(path) or fetch(u, path):
            files.append(rel)
    c['media_files'] = files
for c in comments:
    c['avatar_file'] = avatar_file(c['avatar'])

# ---------- render ----------
def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))

GLOBE = '<svg class="globe" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path fill="#65676b" d="M8 0a8 8 0 1 0 0 16A8 8 0 0 0 8 0zm5.9 7h-2.2a11 11 0 0 0-1-4.1A6.5 6.5 0 0 1 13.9 7zM8 1.5c.7 1 1.3 2.6 1.6 5.5H6.4c.3-2.9.9-4.5 1.6-5.5zM4.3 2.9a11 11 0 0 0-1 4.1H1.1a6.5 6.5 0 0 1 3.2-4.1zM1.1 8.5h2.2a11 11 0 0 0 1 4.1 6.5 6.5 0 0 1-3.2-4.1zm3.2 4.6c.3-1 .5-2.2.6-3.6h2.7c-.3 2.9-.9 4.5-1.6 5.5a6.5 6.5 0 0 1-1.7-1.9zm5.4-3.6c.1 1.4.3 2.6.6 3.6a6.5 6.5 0 0 1-1.7 1.9c-.7-1-1.3-2.6-1.6-5.5h2.7z"/></svg>'
LIKE_SVG = '<span class="rbadge"><span class="rb-like">👍</span><span class="rb-heart">❤️</span></span>'

rows = []
for c in comments:
    av = ('<img class="c-av" src="%s" alt="">' % c['avatar_file']) if c['avatar_file'] else '<span class="c-av c-av-empty">%s</span>' % esc(c['author'][:1])
    media_html = ''
    for f in c['media_files']:
        media_html += '<div class="c-media"><img src="%s" alt=""></div>' % f
    auth_badge = '<span class="c-author-badge">Author</span>' if c['is_author'] else ''
    rx = ''
    if c['reactions']:
        rx = '<span class="c-rx"><span class="c-rx-icon">👍</span>%s</span>' % c['reactions']
    cls = 'c-item d%d' % c['depth']
    rows.append(
        '<div class="%s">%s<div class="c-main"><div class="c-bubble"><a class="c-name">%s</a>%s<span class="c-text">%s</span></div>%s'
        '<div class="c-meta"><span class="c-time">%s</span>%s%s<span class="c-acts"><b>Like</b><b>Reply</b></span></div></div></div>'
        % (cls, av, esc(c['author']), auth_badge, esc(c['body']).replace('\n', '<br>'), media_html, c['time'], rx, '')
    )

n_top = sum(1 for c in comments if c['depth'] == 1)
n_rep = len(comments) - n_top

html = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(author)s — عندي سؤال بدون تهريج</title>
<meta name="description" content="نسخة ثابتة من بوست فيسبوك عام وكل تعليقاته وردوده">
<style>
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:#f0f2f5;color:#050505;
 font-family:"Segoe UI Historic","Segoe UI",-apple-system,Helvetica,Arial,sans-serif;
 font-size:15px;line-height:1.34;-webkit-font-smoothing:antialiased}
a{text-decoration:none;color:inherit}
.topbar{background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.12);height:56px;display:flex;align-items:center;padding:0 16px;position:sticky;top:0;z-index:5}
.logo{color:#1877f2;font-weight:800;font-size:26px;letter-spacing:-.6px;font-family:"Segoe UI",Helvetica,Arial,sans-serif}
.wrap{max-width:680px;margin:16px auto 40px;padding:0 8px}
.post{background:#fff;border-radius:8px;box-shadow:0 1px 2px rgba(0,0,0,.2);padding:12px 16px 8px}
.p-head{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.p-av{width:40px;height:40px;border-radius:50%%;object-fit:cover;flex:0 0 40px;background:#e4e6eb}
.p-author{font-weight:600;font-size:15px;color:#050505}
.p-time{color:#65676b;font-size:13px;display:flex;align-items:center;gap:4px;margin-top:1px}
.p-text{white-space:pre-wrap;font-size:15px;color:#050505;margin:0 0 12px;word-wrap:break-word;overflow-wrap:break-word}
.p-reactions{display:flex;align-items:center;gap:6px;color:#65676b;font-size:15px;padding:2px 0 8px;direction:ltr;justify-content:flex-start}
.rbadge{display:inline-flex;align-items:center}
.rbadge span{width:18px;height:18px;border-radius:50%%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;background:#fff;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.06)}
.rb-like{background:#1877f2;z-index:2}
.rb-heart{background:#f3425f;margin-inline-start:-6px;z-index:1}
.p-counts{display:flex;justify-content:space-between;color:#65676b;font-size:15px;padding:4px 0 10px;border-bottom:1px solid #ced0d4;direction:ltr}
.p-actions{display:flex;justify-content:space-around;padding:6px 0 2px;border-bottom:1px solid #ced0d4;margin-bottom:4px;color:#65676b;font-weight:600;font-size:15px}
.p-actions span{flex:1;text-align:center;padding:6px 0;border-radius:6px}
.comments{padding-top:6px}
.c-item{display:flex;gap:8px;margin:8px 0 0;align-items:flex-start}
.c-item.d2{margin-inline-start:44px}
.c-item.d3{margin-inline-start:80px}
.c-av{width:32px;height:32px;border-radius:50%%;object-fit:cover;flex:0 0 32px;background:#e4e6eb}
.c-av-empty{display:flex;align-items:center;justify-content:center;color:#65676b;font-weight:600;font-size:14px}
.c-main{flex:1 1 auto;min-width:0}
.c-bubble{background:#f0f2f5;border-radius:18px;padding:8px 12px;display:inline-block;max-width:100%%}
.c-name{font-weight:600;font-size:13px;color:#050505;display:block;margin-bottom:1px}
.c-author-badge{font-size:11px;font-weight:600;color:#1877f2;display:inline-block;margin-inline-start:6px}
.c-text{font-size:15px;color:#050505;white-space:pre-wrap;word-wrap:break-word;overflow-wrap:break-word}
.c-media{margin-top:6px}
.c-media img{max-width:260px;width:100%%;border-radius:12px;display:block}
.c-meta{display:flex;align-items:center;gap:10px;color:#65676b;font-size:12px;padding:4px 12px 0;font-weight:600}
.c-rx{display:inline-flex;align-items:center;gap:3px;background:#fff;border-radius:10px;padding:1px 5px;font-size:12px;color:#65676b;box-shadow:0 1px 2px rgba(0,0,0,.15);margin-top:-8px}
.c-rx-icon{font-size:10px;background:#1877f2;color:#fff;border-radius:50%%;width:14px;height:14px;display:inline-flex;align-items:center;justify-content:center}
.c-acts{display:flex;gap:14px;margin-inline-start:auto}
.c-acts b{font-weight:600;color:#65676b}
.note{max-width:680px;margin:0 auto 40px;padding:0 16px;color:#8a8d91;font-size:12px;line-height:1.6;text-align:center}
.note a{color:#1877f2}
@media(max-width:520px){.c-item.d2{margin-inline-start:24px}.c-item.d3{margin-inline-start:44px}}
</style>
</head>
<body>
<div class="topbar"><div class="logo">facebook</div></div>
<div class="wrap">
<article class="post">
  <header class="p-head">
    %(post_avatar)s
    <div>
      <div class="p-author">%(author)s</div>
      <div class="p-time">%(time)s · %(globe)s</div>
    </div>
  </header>
  <div class="p-text">%(post_text)s</div>
  <div class="p-reactions">%(like_svg)s<span>%(reactions)s</span><span>All reactions:</span></div>
  <div class="p-counts"><span>%(comments)s comments</span><span>%(shares)s shares</span></div>
  <div class="p-actions"><span>👍 Like</span><span>💬 Comment</span><span>↗ Share</span></div>
  <div class="comments">
%(rows)s
  </div>
</article>
</div>
<div class="note">
  نسخة ثابتة (أرشيف) من بوست عام على فيسبوك، منشور %(date)s.<br>
  البوست الأصلي: <a href="%(source)s">%(source)s</a><br>
  الصفحة بتحتوي %(n_top)s تعليق أساسي و %(n_rep)s رد — إجمالي %(n_all)s من %(comments)s تعليق ظاهر على البوست.
</div>
</body>
</html>
"""

post_avatar_html = ('<img class="p-av" src="%s" alt="%s">' % (post_av, 'Hagar Nour-elden')) if post_av else '<span class="p-av"></span>'

out = html % {
    'author': 'Hagar Nour-elden',
    'time': TIME,
    'globe': GLOBE,
    'post_text': esc(POST_TEXT),
    'like_svg': LIKE_SVG,
    'reactions': COUNTS['reactions'],
    'comments': COUNTS['comments'],
    'shares': COUNTS['shares'],
    'rows': '\n'.join(rows),
    'date': DATE,
    'source': 'https://www.facebook.com/100011713411941/posts/2904956673238085/',
    'post_avatar': post_avatar_html,
    'n_top': n_top,
    'n_rep': n_rep,
    'n_all': len(comments),
}

open(os.path.join(BASE, 'index.html'), 'w').write(out)
json.dump({'post': {'author': 'Hagar Nour-elden', 'text': POST_TEXT, 'date': DATE, 'counts': COUNTS},
           'comments': comments}, open(os.path.join(BASE, 'data.json'), 'w'), ensure_ascii=False, indent=1)
print('top', n_top, 'replies', n_rep, 'total', len(comments))
print('avatars ok', sum(1 for c in comments if c['avatar_file']), 'of', len(comments), '| post av', bool(post_av))
print('media', [(c['i'], c['media_files']) for c in comments if c['media_files']])
print('html bytes', len(out))
