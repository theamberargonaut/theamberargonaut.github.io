#!/usr/bin/env python3
"""Write the pages of episodes that tools/new_videos.py found (entries with "auto": true in data/episodes.json).

This repository holds only the finished pages, so the script works on them directly: it writes saga/<slug>/, the episode's
card on every page that shows it, "Latest episode" on the home page, and the sitemap. Every other byte stays as it is,
and running it twice changes nothing. A page that was written by hand keeps its own introduction, figures and wording.

Only the three most-viewed episodes (data/ranking.json, kept by tools/new_videos.py) are promoted: they lead the home page
and the library in that order. Every other episode's card is hidden wherever it appears, kept in the page so it can come
back unchanged, and its own page stays where it is.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://theamberargonaut.github.io/"
MODEL = "saga/out-of-chaos/index.html"           # the page whose header and footer new pages share
AUTO = "<!--from the video's description-->"
CARD = re.compile(r'<article class="ep-card[^"]*"[^>]*>.*?</article>', re.S)
OPEN = re.compile(r'<article class="(ep-card[^"]*)"[^>]*>')
HIDE = ' hidden style="display:none"'            # the stylesheet gives wide cards display:grid, which beats [hidden] alone
MONTHS = "January February March April May June July August September October November December".split()
esc = html.escape


def read(path: str) -> str:
    return (ROOT / path).read_bytes().decode("utf-8")


def write(path: str, text: str) -> None:
    p = ROOT / path
    data = text.encode("utf-8")
    if not p.exists() or p.read_bytes() != data:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        print("wrote", path)


def sub1(pattern: str, new: str, text: str, what: str) -> str:
    out, n = re.subn(pattern, lambda _m: new, text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"the page layout has changed: cannot find {what}")
    return out


def grab(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.S)
    return m.group(1) if m else ""


def day(d: str) -> str:
    y, m, dd = d.split("-")
    return f"{int(dd)} {MONTHS[int(m) - 1]} {y}"


def length(s: int | None) -> str:
    if not s:
        return ""
    m = round(s / 60)
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{m} min"


def secs(t: str) -> int:
    n = 0
    for part in t.split(":"):
        n = n * 60 + int(part)
    return n


def picture(slug: str, alt: str, rel: str, sizes: str) -> str:
    b = f"{rel}assets/img/ep-{slug}"
    return (f'<span class="pic " data-prov="episode"><img src="{b}-1280.webp" srcset="{b}-640.webp 640w, {b}-1280.webp 1280w" sizes="{sizes}" '
            f'width="1280" height="720" alt="{esc(alt)}" loading=lazy decoding="async"></span>')


def names(e: dict) -> tuple[str, str]:
    title, _, subtitle = e["title"].partition(": ")
    return title, subtitle


def facts(e: dict) -> dict:
    """The wording for an episode: from its hand-written page when there is one, otherwise from the video's description."""
    path = f"saga/{e['slug']}/index.html"
    old = read(path) if (ROOT / path).exists() else ""
    title, subtitle = names(e)
    f = {"slug": e["slug"], "title": title, "subtitle": subtitle, "path": path}
    if old and AUTO not in old:
        f.update(mark=grab(r'<p class="mark">(.*?)</p>', old), lede=grab(r'<p class="lede">(.*?)</p>', old), written=True,
                 prose=grab(r'<section class="block prose">(.*?)</section>', old), figures=grab(r'<div class="fig-grid compact">(.*?)</div></section>', old),
                 desc=grab(r'<meta name="description" content="(.*?)">', old))
        if not (f["mark"] and f["lede"] and f["prose"]):
            raise SystemExit(f"cannot read the written page {path}")
        return f
    paras = e.get("description") or []
    lede = paras[0] if paras else (subtitle or title)
    rest = paras[1:] or []
    f.update(mark=f"Saga · {e['number']}" if e.get("number") else "The Saga", lede=esc(lede), written=False,
             prose=AUTO + "".join(f"<p>{esc(p)}</p>" for p in rest), figures=figures(e), desc=esc(" ".join(paras)[:220] or e["title"]))
    return f


def figures(e: dict) -> str:
    """Cards for the Pantheon entries named in the title, description or chapters."""
    text = " ".join([e["title"], *(e.get("description") or []), *(c["title"] for c in e.get("chapters") or [])])
    cards = []
    for m in re.finditer(r'<a class="fig-card" href="\.\./(pantheon/[^"]+)".*?</a>', read("pantheon/index.html"), re.S):
        name = html.unescape(grab(r'<span class="fig-name">(.*?)</span>', m.group(0)))
        at = re.search(r"\b" + re.escape(name) + r"\b", text)
        if at:
            card = re.sub(r"<span class=fig-epithet>.*?</span>", "", m.group(0)).replace('class="fig-card"', 'class="fig-card small"')
            cards.append((at.start(), card.replace('"../', '"../../').replace(", ../", ", ../../")))
    cards = [c for _, c in sorted(cards)[:12]]
    # Characters who appear in the film but are not named in its YouTube text: data/extra_figures.json {episode slug: [pantheon slug]}.
    extra = ROOT / "data" / "extra_figures.json"
    for who in (json.loads(read("data/extra_figures.json")).get(e["slug"], []) if extra.exists() else []):
        m = re.search(rf'<a class="fig-card" href="\.\./pantheon/{re.escape(who)}/".*?</a>', read("pantheon/index.html"), re.S)
        if m and not any(f'pantheon/{who}/"' in c for c in cards):
            c = re.sub(r"<span class=fig-epithet>.*?</span>", "", m.group(0)).replace('class="fig-card"', 'class="fig-card small"')
            cards.append(c.replace('"../', '"../../').replace(", ../", ", ../../"))
    return "".join(cards)


def card(e: dict, f: dict, rel: str, wide: bool) -> str:
    href = f"{rel}saga/{e['slug']}/"
    alt = f["title"] + (": " + f["subtitle"] if f["subtitle"] else "")
    badge = f"<span class='badge'>{length(e.get('duration_s'))}</span>" if e.get("duration_s") else ""
    return (f'<article class="ep-card{" wide" if wide else ""}"><a href="{href}" class="ep-media">'
            f'{picture(e["slug"], alt, rel, "(max-width:800px) 100vw, 640px")}{badge}</a>'
            f'<div class="ep-body"><p class="mark">{f["mark"]}</p><h3><a href="{href}">{esc(f["title"])}</a></h3>'
            f'<p class="ep-sub">{esc(f["subtitle"])}</p><p>{f["lede"]}</p><p class=small>Published {day(e["published_at"])}</p></div></article>')


def episode_page(e: dict, f: dict) -> str:
    rel, vid = "../../", e["youtube_id"]
    watch = f"https://www.youtube.com/watch?v={vid}"
    full = f["title"] + (": " + f["subtitle"] if f["subtitle"] else "")
    url = f"{BASE}saga/{e['slug']}/"
    image = f"{BASE}assets/img/ep-{e['slug']}-1280.webp"
    chapters = e.get("chapters") or []
    page = read(MODEL)

    page = sub1(r"<title>.*?</title>", f"<title>{esc(full)} · The Amber Argonaut</title>", page, "the title")
    for attr, value in (('name="description"', f["desc"]), ('property="og:title"', esc(full)), ('property="og:description"', f["desc"]),
                        ('property="og:url"', url), ('property="og:image"', image)):
        page = sub1(rf'<meta {attr} content="[^"]*">', f'<meta {attr} content="{value}">', page, attr)
    page = sub1(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', page, "the canonical link")

    video = {"@context": "https://schema.org", "@type": "VideoObject", "name": e["title"], "description": html.unescape(f["desc"]),
             "thumbnailUrl": [image], "uploadDate": e["published_at"], "contentUrl": watch,
             "embedUrl": f"https://www.youtube-nocookie.com/embed/{vid}", "inLanguage": "en",
             "publisher": {"@type": "Organization", "name": "The Amber Argonaut", "logo": {"@type": "ImageObject", "url": BASE + "assets/brand/emblem-512.png"}}}
    if e.get("duration_s"):
        video["duration"] = f"PT{e['duration_s'] // 3600}H{e['duration_s'] % 3600 // 60}M{e['duration_s'] % 60}S"
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + u} for i, (u, n) in
        enumerate([("", "Home"), ("saga/", "The Saga"), (f"saga/{e['slug']}/", f["title"])])]}
    ld = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + "</script>" for x in (video, crumbs))
    page = sub1(r'(?:<script type="application/ld\+json">.*?</script>)+', ld, page, "the structured data")

    info = " · ".join(x for x in (f'<a href="{watch}" rel="noopener">Watch on YouTube</a>', length(e.get("duration_s")), "Published " + day(e["published_at"])) if x)
    chapter_html = "" if not chapters else (
        '<section class="block" aria-labelledby="ch-h"><h2 id="ch-h">Chapters</h2><ol class="chapters">' + "".join(
            f'<li><a href="{watch}&amp;t={secs(c["t"])}s" rel="noopener"><span class="t">{esc(c["t"])}</span><span>{esc(c["title"])}</span></a></li>'
            for c in chapters) + "</ol></section>")
    figure_html = "" if not f["figures"] else (
        '<section class="block" aria-labelledby="fg-h"><h2 id="fg-h">Figures in this story</h2><div class="fig-grid compact">' + f["figures"] + "</div></section>")
    main = f"""<main id="main" tabindex="-1">
<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="../../">Home</a></li><li><a href="../../saga/">The Saga</a></li><li aria-current="page">{esc(f["title"])}</li></ol></nav>
<article class="episode">
<header class="ep-head"><div class="wrap narrow"><p class="mark">{f["mark"]}</p><h1>{esc(f["title"])}</h1><p class="ep-sub">{esc(f["subtitle"])}</p>
<p class="lede">{f["lede"]}</p></div></header>
<div class="wrap narrow"><div class="video"><button class="yt-facade" type="button" data-yt="{vid}" aria-label="Play {esc(f["title"])} (loads YouTube)">{picture(e["slug"], f["title"], rel, "(max-width:960px) 100vw, 960px")}<span class="play" aria-hidden="true"></span><span class="yt-note">Plays from YouTube when you press play</span></button><p class="small center">{info}</p></div>
<section class="block prose">{f["prose"]}</section>
{chapter_html}
{figure_html}
<section class="block"><p class="small">Ancient sources, music and full credits are listed in the <a href="{watch}" rel="noopener">episode's description on YouTube</a>.</p></section>
</div></article>
</main>"""
    return sub1(r'<main id="main".*?</main>', main, page, "the main part")


def is_card_of(slug: str, text: str) -> bool:
    return f'saga/{slug}/" class="ep-media"' in text


def swap_cards(e: dict, f: dict | None) -> None:
    """Renew (or, without f, take out) this episode's card wherever a page shows it."""
    for p in sorted(ROOT.rglob("*.html")):
        if ".git" in p.parts:
            continue
        path = p.relative_to(ROOT).as_posix()
        text = p.read_bytes().decode("utf-8")
        if f'saga/{e["slug"]}/" class="ep-media"' not in text:
            continue
        rel = "../" * path.count("/")

        def renew(m):
            if not is_card_of(e["slug"], m.group(0)):
                return m.group(0)
            return card(e, f, rel, "ep-card wide" in m.group(0)) if f else ""
        write(path, CARD.sub(renew, text))


def ranked(eps: list[dict]) -> list[dict]:
    """Published episodes in the order the site promotes them: the ranking's three, or newest first without one."""
    out = sorted((e for e in eps if e.get("status") == "published"), key=lambda e: e["published_at"], reverse=True)
    rank = ROOT / "data" / "ranking.json"
    if rank.exists():
        by_id = {e.get("youtube_id"): e for e in out}
        top = [by_id[i] for i in json.loads(read("data/ranking.json")).get("top", []) if i in by_id][:3]
        out = top or out[:1]
    return out


def slug_of(c: str) -> str:
    return grab(r'saga/([^/"]+)/" class="ep-media"', c)


def show_only(eps: list[dict]) -> None:
    """Hide the card of every published episode outside the promoted ones (its own page aside), show the promoted ones,
    and put them first in the library, in ranking order."""
    shown = [e["slug"] for e in ranked(eps)]
    hidden = {e["slug"] for e in eps if e.get("status") == "published"} - set(shown)
    for p in sorted(ROOT.rglob("*.html")):
        if ".git" in p.parts:
            continue
        path = p.relative_to(ROOT).as_posix()
        text = p.read_bytes().decode("utf-8")

        def mark(m):
            c, slug = m.group(0), slug_of(m.group(0))
            hide = slug in hidden and path != f"saga/{slug}/index.html"
            return OPEN.sub(lambda o: f'<article class="{o.group(1)}"{HIDE if hide else ""}>', c, count=1)
        new = CARD.sub(mark, text)
        if path == "saga/index.html":
            cards = list(CARD.finditer(new))
            if cards:
                first, last = cards[0].start(), cards[-1].end()
                if not new[first:last].replace("".join(c.group(0) for c in cards), "").strip():   # the cards sit side by side
                    order = sorted(cards, key=lambda c: shown.index(slug_of(c.group(0))) if slug_of(c.group(0)) in shown else len(shown))
                    new = new[:first] + "".join(c.group(0) for c in order) + new[last:]
        write(path, new)


def home(eps: list[dict]) -> None:
    """The most-viewed episode first and large, then the next, then anything still to come."""
    text, library = read("index.html"), read("saga/index.html")
    at = re.search(r'<div class="ep-row">(.*?)</div>\s*</div>\s*</section>', text, re.S)   # may be empty after a take-down
    if not at:
        raise SystemExit("the page layout has changed: cannot find the latest episode on the home page")
    row = at.group(1)
    out = ranked(eps)
    cards = []
    for i, e in enumerate(out[:2]):
        c = next((m.group(0) for m in CARD.finditer(library) if is_card_of(e["slug"], m.group(0))), None)
        if not c:
            raise SystemExit(f"{e['slug']} has no card in the library")
        c = OPEN.sub(lambda o: f'<article class="{o.group(1)}">', c.replace('"../', '"').replace(", ../", ", "), count=1)
        cards.append(c if i == 0 else c.replace("ep-card wide", "ep-card"))
    cards += [m.group(0) for m in CARD.finditer(row) if "is-upcoming" in m.group(0)]
    text = text[:at.start(1)] + "".join(cards) + text[at.end(1):]
    newest = max((e for e in eps if e.get("status") == "published"), key=lambda e: e["published_at"], default=None)
    label = "Latest episode" if out and out[0] is newest else "Featured episode"
    text = re.sub(r'(<p class="kicker">)(?:Latest|Featured) episode(</p><h2 id="latest-h">)', lambda m: m.group(1) + label + m.group(2), text, count=1)
    write("index.html", text)


def main() -> int:
    eps = json.loads(read("data/episodes.json"))["episodes"]
    auto = [e for e in eps if e.get("auto")]
    if not auto and not (ROOT / "data" / "ranking.json").exists():
        print("no automatic episodes and no ranking; pages left as they are")
        return 0
    for e in sorted((e for e in auto if e["status"] == "published"), key=lambda e: e["published_at"]):
        if not (ROOT / f"assets/img/ep-{e['slug']}-1280.webp").exists():
            raise SystemExit(f"{e['slug']} has no thumbnail")
        f = facts(e)
        write(f["path"], episode_page(e, f))
        swap_cards(e, f)
        library = read("saga/index.html")
        if not is_card_of(e["slug"], library):
            last = list(CARD.finditer(library))[-1]
            write("saga/index.html", library[:last.end()] + card(e, f, "../", True) + library[last.end():])
        sitemap, loc = read("sitemap.xml"), f"<loc>{BASE}saga/{e['slug']}/</loc>"
        line = f"  <url>{loc}<lastmod>{e['published_at']}</lastmod></url>"
        if loc not in sitemap:
            sitemap = sitemap.replace("</urlset>", line + "\n</urlset>")
        write("sitemap.xml", sitemap)
    for e in (e for e in auto if e["status"] == "hidden"):
        swap_cards(e, None)
        shutil.rmtree(ROOT / "saga" / e["slug"], ignore_errors=True)
        write("sitemap.xml", re.sub(rf"  <url><loc>{re.escape(BASE)}saga/{re.escape(e['slug'])}/</loc>.*?</url>\n", "", read("sitemap.xml")))
    home(eps)
    show_only(eps)
    return check(eps)


def check(eps: list[dict]) -> int:
    """Every link and picture on the pages must exist."""
    bad = []
    for p in ROOT.rglob("*.html"):
        if ".git" in p.parts or p.name == "404.html":
            continue
        text = p.read_bytes().decode("utf-8")
        for u in re.findall(r'(?:src|href)="([^"#?:]+)["#?]', text):
            t = (p.parent / u).resolve()
            if not (t / "index.html" if u.endswith("/") else t).exists():
                bad.append(f"{p.relative_to(ROOT).as_posix()}: {u}")
    if bad:
        print("broken links:", *bad[:10], sep="\n  ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
