#!/usr/bin/env python3
"""Собирает блог сайта «Тут твой аромат» из файлов blog/posts/*.md.

Запуск из корня репозитория:  python3 deploy/blog.py
Что делает:
  1. каждую статью blog/posts/<slug>.md превращает в blog/<slug>/index.html;
  2. пересобирает список статей blog/index.html;
  3. пересобирает sitemap.xml (главная, игры, блог, статьи).

Формат статьи: сверху блок настроек между строками '---', дальше текст в простом markdown:
  ## и ### заголовки, абзацы, списки '- ' и '1. ', таблицы '| a | b |',
  '> ' врезка, **жирный**, [ссылка](/адрес), ![подпись](/img/файл.jpg).
Настройки: title (заголовок H1), seo_title (тег title, до ~65 знаков), description (до ~160 знаков),
date (ГГГГ-ММ-ДД), updated (необязательно), kicker (рубрика над заголовком), image (картинка для соцсетей),
draft: yes (статья не публикуется).
Внешних зависимостей нет, нужен только Python 3.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

SITE = "https://tut-tvoy-aromat.ru"
ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "blog" / "posts"
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]

# Страницы сайта, которые всегда идут в sitemap (кроме статей)
STATIC_PAGES = [("/", "weekly", "1.0"), ("/blog/", "weekly", "0.8"), ("/quiz/", "monthly", "0.6"),
                ("/obraz/", "monthly", "0.6"), ("/kvizy/", "monthly", "0.6"),
                ("/advent/", "weekly", "0.7"), ("/en/", "monthly", "0.3")]

METRIKA = """<!-- Yandex.Metrika counter -->
<script type="text/javascript">
    (function(m,e,t,r,i,k,a){
        m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=114928328', 'ym');

    ym(114928328, 'init', {ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true});
</script>
<noscript><div><img src="https://mc.yandex.ru/watch/114928328" style="position:absolute; left:-9999px;" alt="" /></div></noscript>
<!-- /Yandex.Metrika counter -->
"""

EXTRA_HEAD = """<style>@view-transition{navigation:auto}::view-transition-old(root){animation:vt-out .35s ease both}::view-transition-new(root){animation:vt-in .45s ease both}@keyframes vt-out{to{opacity:0;transform:translateY(-12px)}}@keyframes vt-in{from{opacity:0;transform:translateY(16px)}}@media (prefers-reduced-motion:reduce){::view-transition-old(root),::view-transition-new(root){animation:none}}</style>
<style>a.back{display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;flex:0 0 38px;border-radius:50%;border:1px solid rgba(107,46,42,.25);color:#6b2e2a;margin-right:12px;background:rgba(255,255,255,.6);transition:background .2s}a.back:hover{background:#fff}header .wrap,header .bar{display:flex;align-items:center}header .logo{margin-right:auto;white-space:nowrap;flex-shrink:0}@media(max-width:430px){header nav{display:none}}</style>
"""
BACK = """    <a class="back" href="/" aria-label="Назад" title="Назад"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg></a>
"""
BACK_SCRIPT = """<script>(function(){var k='y:'+location.pathname;addEventListener('pagehide',function(){try{sessionStorage.setItem(k,scrollY)}catch(e){}});var n=performance.getEntriesByType&&performance.getEntriesByType('navigation')[0];var y=null;try{y=sessionStorage.getItem(k)}catch(e){}if(y&&n&&n.type==='back_forward'){var go=function(){scrollTo({top:+y,behavior:'instant'})};addEventListener('load',function(){go();setTimeout(go,300)})}var b=document.querySelector('a.back');if(b)b.addEventListener('click',function(e){try{var r=document.referrer?new URL(document.referrer):null;if(r&&r.origin===location.origin&&history.length>1){e.preventDefault();history.back()}}catch(_){}})})();</script>
"""

ICON = ('<svg viewBox="0 0 22 26" fill="none" stroke="currentColor" stroke-width="2"><rect x="7" y="1" width="8" height="5" rx="1.5"/>'
        '<path d="M11 8 4 5.5v6L11 9l7 2.5v-6z" stroke-linejoin="round"/><rect x="2" y="9" width="18" height="16" rx="4"/></svg>')

HEADER = f"""<header>
  <div class="wrap">
{BACK}    <a class="logo" href="/" aria-label="Тут твой аромат, на главную">{ICON}<span class="lockup"><i aria-hidden="true">тут</i>ТВОЙ АРОМАТ</span></a>
    <nav><a href="/#advent">Адвенты</a><a href="/#boxes">Боксы</a><a href="/#catalog">Каталог</a><a class="keep" href="/blog/">Блог</a></nav>
  </div>
</header>"""

FOOTER = """<footer>
  <div class="wrap">
    <span>«Тут твой аромат» · парфюмерный бутик · Санкт-Петербург · доставка по всей России</span>
    <a href="/">Главная</a><a href="/blog/">Блог</a><a href="/quiz/">Парфюмерный портрет</a>
    <a href="https://instagram.com/tut_tvoy_aromat" target="_blank" rel="noopener">Instagram</a>
    <a href="https://vk.ru/tut_tvoy_aromat" target="_blank" rel="noopener">ВКонтакте</a>
  </div>
</footer>"""

CTA = """<div class="cta">
  <h2>Подберём аромат под вас</h2>
  <p>Расскажите, кому выбираете подарок и что этот человек любит, и мы предложим варианты: распив, бокс или адвент. Подбор бесплатный.</p>
  <a class="btn" href="https://ig.me/m/tut_tvoy_aromat" target="_blank" rel="noopener">Напишите нам в директ</a>
</div>"""



def img_attrs(src):
    """src картинки статьи: если рядом лежит .webp той же картинки, берём его (он легче),
    и добавляем размеры, чтобы страница не прыгала при загрузке."""
    local = ROOT / src.lstrip("/")
    webp = local.with_suffix(".webp")
    if src.startswith("/img/") and webp.exists():
        src, local = src.rsplit(".", 1)[0] + ".webp", webp
    attrs = f'src="{html.escape(src)}"'
    try:
        from PIL import Image
        with Image.open(local) as im:
            attrs += f' width="{im.width}" height="{im.height}"'
    except Exception:
        pass
    return attrs

def head(title, desc, url, image, og_type="article", extra=""):
    t, d = html.escape(title), html.escape(desc)
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Тут твой аромат">
<meta property="og:locale" content="ru_RU">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="{SITE}{image}">
<meta name="theme-color" content="#F3EBDD">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon-120.png" type="image/png" sizes="120x120">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/blog/blog.css">
{extra}{METRIKA}{EXTRA_HEAD}</head>
<body>
"""


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: link(m.group(1), m.group(2)), s)
    return s


def link(text, href):
    ext = href.startswith("http") and "tut-tvoy-aromat.ru" not in href
    attrs = ' target="_blank" rel="noopener"' if ext else ""
    return f'<a href="{html.escape(href)}"{attrs}>{text}</a>'


def md(text):
    out, para, lst, table = [], [], None, []

    def flush():
        nonlocal para, lst, table
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None
        if table:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table
                    if not re.match(r"^\|?\s*:?-{2,}", r.strip())]
            h = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>")
            table = []

    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush(); continue
        if line.startswith("|"):
            if para or lst: flush()
            table.append(line); continue
        if table: flush()
        m = re.match(r"^(#{2,3})\s+(.*)", line)
        if m:
            flush(); n = len(m.group(1)); out.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); continue
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", line)
        if m:
            flush(); alt = html.escape(m.group(1))
            out.append(f'<figure><img {img_attrs(m.group(2))} alt="{alt}" loading="lazy" decoding="async"><figcaption>{alt}</figcaption></figure>'); continue
        if line.startswith("> "):
            flush(); out.append(f'<div class="note">{inline(line[2:])}</div>'); continue
        m = re.match(r"^(-|\d+\.)\s+(.*)", line)
        if m:
            if para: flush()
            tag = "ul" if m.group(1) == "-" else "ol"
            if lst and lst[0] != tag: flush()
            if not lst: lst = (tag, [])
            lst[1].append(m.group(2)); continue
        if lst and raw.startswith("  "):
            lst[1][-1] += " " + line.strip(); continue
        if lst: flush()
        para.append(line.strip())
    flush()
    return "\n".join(out)


def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise SystemExit(f"{path}: нет блока настроек между строками ---")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    for k in ("title", "description", "date"):
        if not meta.get(k):
            raise SystemExit(f"{path}: не заполнено поле {k}")
    meta["slug"] = path.stem
    meta["body"] = m.group(2)
    meta.setdefault("seo_title", meta["title"])
    meta.setdefault("image", "/img/kollekciya.jpg")
    meta.setdefault("kicker", "Блог")
    return meta


def ru_date(iso):
    y, mo, d = map(int, iso.split("-"))
    return f"{d} {MONTHS[mo - 1]} {y}"


def build_post(p, others):
    url = f"{SITE}/blog/{p['slug']}/"
    ld = [{
        "@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
        "description": p["description"], "image": SITE + p["image"], "datePublished": p["date"],
        "dateModified": p.get("updated", p["date"]), "inLanguage": "ru", "mainEntityOfPage": url,
        "author": {"@type": "Organization", "name": "Тут твой аромат", "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": "Тут твой аромат", "url": SITE + "/"},
    }, {
        "@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Главная", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Блог", "item": SITE + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]}]
    extra = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in ld)
    more = "".join(f'<li><a href="/blog/{o["slug"]}/">{html.escape(o["title"])}</a></li>' for o in others[:3])
    upd = f" · обновлено {ru_date(p['updated'])}" if p.get("updated") else ""
    page = head(p["seo_title"], p["description"], url, p["image"], extra=extra) + f"""{HEADER}
<main><article class="wrap">
  <nav class="crumbs"><a href="/">Главная</a> / <a href="/blog/">Блог</a></nav>
  <div class="kicker">{html.escape(p['kicker'])}</div>
  <h1>{html.escape(p['title'])}</h1>
  <div class="meta">{ru_date(p['date'])}{upd}</div>
{md(p['body'])}
{CTA}
{'<div class="more"><h3>Ещё в блоге</h3><ul>' + more + '</ul></div>' if more else ''}
</article></main>
{FOOTER}
{BACK_SCRIPT}</body>
</html>
"""
    out = ROOT / "blog" / p["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")


def build_index(posts):
    url = f"{SITE}/blog/"
    items = "".join(
        f'<li><div class="kicker">{html.escape(p["kicker"])}</div><h2><a href="/blog/{p["slug"]}/">{html.escape(p["title"])}</a></h2>'
        f'<p>{html.escape(p["description"])}</p></li>' for p in posts)
    page = head("Блог о парфюмерии: подарки, распивы, подбор аромата · Тут твой аромат",
                "Простыми словами о парфюмерии: что подарить на праздник, чем распив отличается от миниатюры и как выбрать аромат без похода по магазинам.",
                url, "/img/kollekciya.jpg", og_type="website") + f"""{HEADER}
<main><div class="wrap">
  <nav class="crumbs"><a href="/">Главная</a> / Блог</nav>
  <div class="kicker">Блог «Тут твой аромат»</div>
  <h1>Об ароматах простыми словами</h1>
  <p class="lead">Рассказываем, как выбрать аромат себе и в подарок, не разбираясь в молекулах и сложных названиях.</p>
  <ul class="posts">{items}</ul>
{CTA}
</div></main>
{FOOTER}
{BACK_SCRIPT}</body>
</html>
"""
    (ROOT / "blog" / "index.html").write_text(page, encoding="utf-8")


def build_sitemap(posts):
    today = date.today().isoformat()
    rows = [f"  <url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod><changefreq>{f}</changefreq><priority>{pr}</priority></url>"
            for u, f, pr in STATIC_PAGES]
    rows += [f"  <url><loc>{SITE}/blog/{p['slug']}/</loc><lastmod>{p.get('updated', p['date'])}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>"
             for p in posts]
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n"
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")


def build_teaser(posts):
    """Блок «Блог» на главной между <!--BLOG--> и <!--/BLOG--> (три свежие статьи)."""
    idx = ROOT / "index.html"
    s = idx.read_text(encoding="utf-8")
    if "<!--BLOG-->" not in s:
        return
    tpl = '<a class="b-card" href="blog/{slug}/"><small>{kicker}</small><b>{title}</b><span>{desc}</span></a>'
    cards = "".join(tpl.format(slug=p["slug"], kicker=html.escape(p["kicker"]), title=html.escape(p["title"]),
                               desc=html.escape(p["description"])) for p in posts[:3])
    block = f"""<!--BLOG-->
<section class="blog-teaser" id="blog">
  <div class="wrap">
    <div class="kicker">Блог</div>
    <h2>Об ароматах простыми словами</h2>
    <p class="lead">Как выбрать аромат себе и в подарок, не разбираясь в молекулах и сложных названиях.</p>
    <div class="b-grid">{cards}</div>
    <a class="btn btn-ghost" href="blog/">Все статьи</a>
  </div>
</section>
<!--/BLOG-->"""
    s = re.sub(r"<!--BLOG-->.*?<!--/BLOG-->", lambda m: block, s, flags=re.S)
    idx.write_text(s, encoding="utf-8")


def main():
    posts = [parse(f) for f in sorted(POSTS.glob("*.md"))]
    posts = [p for p in posts if p.get("draft", "").lower() not in ("yes", "да", "true")]
    posts.sort(key=lambda p: p["date"], reverse=True)
    for p in posts:
        build_post(p, [o for o in posts if o is not p])
    build_index(posts)
    build_sitemap(posts)
    build_teaser(posts)
    print(f"Готово: статей {len(posts)}, sitemap.xml обновлён.")


if __name__ == "__main__":
    main()
