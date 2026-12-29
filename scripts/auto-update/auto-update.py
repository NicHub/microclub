#!/usr/bin/env python3
"""Synchronise les nouveautés de microclub.ch avec le site Hugo.

Prérequis : Python avec PyYAML, Git, Pandoc, Hugo et un accès en écriture à origin.
"""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from textwrap import wrap
from urllib.parse import parse_qs, unquote, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import yaml


ROOT = Path(__file__).resolve().parents[2]
BASE = "https://microclub.ch/"
AGENDA = Path("data/agenda/agenda.yaml")
THEME = Path("themes/blowfish")
ZONE = ZoneInfo("Europe/Zurich")
RSS_CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
RSS_AUTHOR = "{http://purl.org/dc/elements/1.1/}creator"
ARTICLE_URL = re.compile(r"/(\d{4})/(\d{2})/(\d{2})/([\w.%~'’-]+)/")
COMMENT_SECTION = re.compile(r"^## Commentaires(?:[ \t]+<!--.*?-->)?[ \t]*$", re.M)
MONTHS = "janvier février mars avril mai juin juillet aout septembre octobre novembre décembre".split()
REMOTE_BRANCH = "refs/heads/main"
COMMIT_MESSAGE = "Synchronise les nouveautés de microclub.ch"
IMAGE_SUFFIXES = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
DOCUMENT_SUFFIXES = {".7z", ".csv", ".docx", ".ino", ".odt", ".pdf", ".pptx", ".txt", ".xlsx", ".zip"}
ENV = os.environ.copy()
ENV["PATH"] = os.pathsep.join((ENV.get("PATH", os.defpath), "/opt/homebrew/bin", "/usr/local/bin"))
ENV["GIT_TERMINAL_PROMPT"] = "0"


def run(*args, cwd=ROOT, input=None, capture=False):
    result = subprocess.run(
        args, cwd=cwd, env=ENV, input=input, text=True, check=True,
        stdout=subprocess.PIPE if capture else None, timeout=300,
    )
    return result.stdout if capture else None


def fetch(url, limit=12 * 1024 * 1024):
    request = Request(url, headers={"User-Agent": "Microclub-Hugo-Sync/1.0"})
    with urlopen(request, timeout=25) as response:
        if urlsplit(response.url).hostname != "microclub.ch":
            raise ValueError(f"Redirection hors de microclub.ch : {url}")
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError(f"Réponse trop volumineuse : {url}")
    return body


def wordpress(endpoint, **params):
    return json.loads(fetch(urljoin(BASE, "wp-json/wp/v2/" + endpoint) + "?" + urlencode(params)))


def feed(path):
    channel = ElementTree.fromstring(fetch(urljoin(BASE, path))).find("channel")
    if channel is None:
        raise ValueError(f"Flux RSS sans canal : {path}")
    return channel.findall("item")


def source_link(item):
    link = urlsplit(item.findtext("link", "").strip())
    if link.hostname != "microclub.ch":
        raise ValueError(f"Lien inattendu dans un flux : {link.geturl()}")
    return link


def source_post_id(item):
    guid = urlsplit(item.findtext("guid", ""))
    values = parse_qs(guid.query).get("p", [])
    return int(values[0]) if values else None


def permalink(path):
    return "/" + unquote(path).strip("/") + "/"


def hugo_slug(title, source_slug):
    # WordPress supprime les apostrophes du titre lorsqu’il génère le slug.
    def slug_without_punctuation(text):
        text = text.casefold().replace("œ", "oe").replace("æ", "ae")
        text = "".join(char for char in unicodedata.normalize("NFKD", text)
                       if not unicodedata.combining(char))
        return re.sub(r"[^\w]+", "-", text).strip("-")

    if re.search(r"['’]", title):
        without_apostrophes = slug_without_punctuation(re.sub(r"['’]", "", title))
        match = re.fullmatch(rf"{re.escape(without_apostrophes)}(-\d+)?", source_slug)
        if match:
            corrected = slug_without_punctuation(re.sub(r"['’]", "-", title))
            return corrected + (match[1] or "")
    # Un slug choisi explicitement dans WordPress peut être différent du titre.
    return re.sub(r"['’]", "-", source_slug)


def front_matter(text):
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.S)
    if not match:
        return {}, text, ""
    return yaml.safe_load(match[1]) or {}, text[match.end():], match[1]


def yaml_header(values):
    return "".join(
        f"{key}: {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items()
    )


def thumbnail_svg(title):
    lines = wrap(" ".join(title.split()), width=25, max_lines=3, placeholder="…")
    title_rows = "\n".join(
        f'    <tspan x="96" y="{285 + index * 90}">{escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <title>{escape(" ".join(title.split()))}</title>
  <rect width="1200" height="630" fill="#0f172a"/>
  <path d="M0 0h1200v14H0zM96 540h180v8H96z" fill="#2dd4bf"/>
  <text x="96" y="151" fill="#5eead4" font-family="sans-serif" font-size="36" letter-spacing="6">MICROCLUB</text>
  <text fill="#f8fafc" font-family="sans-serif" font-size="68" font-weight="700">
{title_rows}
  </text>
</svg>
""".encode()


def ensure_thumbnail(file, root, files):
    metadata, body, header = front_matter(files[file].decode())
    if any(value for key, value in metadata.items() if key.lower() == "featureimage"):
        return
    if file.name == "index.md":
        resources = (*file.parent.rglob("*"), *(path for path in files if path.is_relative_to(file.parent)))
        # Blowfish reconnaît également une image à la une par son nom dans un bundle.
        if any(path.suffix.lower() in IMAGE_SUFFIXES | {".svg"}
               and any(word in path.name.lower() for word in ("feature", "cover", "thumbnail"))
               and (path in files or path.is_file()) for path in resources):
            return
        reference = Path("images/featured.svg")
        thumbnail = file.parent / reference
        slug = file.parent.name
    else:
        relative = file.relative_to(root / "content/articles")
        reference = Path("images/articles") / relative.with_suffix(".svg")
        thumbnail = root / "assets" / reference
        slug = file.stem
    title = str(metadata.get("title") or slug.replace("-", " "))
    if thumbnail not in files and not thumbnail.is_file():
        files[thumbnail] = thumbnail_svg(title)
        print(f"Vignette : {title}")
    line = yaml_header({"featureimage": reference.as_posix()}).rstrip("\n")
    if re.search(r"^featureimage[ \t]*:", header, re.M | re.I):
        header = re.sub(r"^featureimage[ \t]*:.*$", line, header, flags=re.M | re.I)
    else:
        header = f"{header}\n{line}".strip()
    files[file] = f"---\n{header}\n---\n{body}".encode()


def local_content(root):
    by_url, by_id = {}, {}
    for directory in ("articles", "pages"):
        for file in (root / "content" / directory).rglob("*.md"):
            metadata, _, _ = front_matter(file.read_text(encoding="utf-8"))
            url = metadata.get("url")
            for alias in metadata.get("aliases") or []:
                by_url.setdefault(permalink(alias), file)
            if url:
                by_url[permalink(url)] = file
            identifier = metadata.get("wordpress_id")
            if identifier:
                by_id[int(identifier)] = file
    return by_url, by_id


def pandoc_html(html):
    return json.loads(run("pandoc", "-f", "html-native_divs-native_spans", "-t", "json",
                          input=html, capture=True))


def asset(url, page_url, files, bundle, *, featured=False):
    absolute = urljoin(page_url, url)
    parts = urlsplit(absolute)
    name = PurePosixPath(unquote(parts.path)).name
    suffix = Path(name).suffix.lower()
    if (parts.hostname != "microclub.ch" or not parts.path.startswith("/wp-content/uploads/")
            or suffix not in IMAGE_SUFFIXES | DOCUMENT_SUFFIXES):
        return None
    folder = "images" if suffix in IMAGE_SUFFIXES else "docs"
    cleaned_name = re.sub(r"[^\w.-]+", "-", name)
    relative = Path(folder) / (f"featured{suffix}" if featured else cleaned_name)
    candidate = relative
    index = 2
    while bundle / candidate in files or (bundle / candidate).exists():
        candidate = relative.with_stem(f"{relative.stem}-{index}")
        index += 1
    files[bundle / candidate] = fetch(absolute, limit=48 * 1024 * 1024)
    return candidate.as_posix()


def markdown(html, page_url, save_asset=None, *, comment=False):
    document = pandoc_html(html)
    copied = {}
    headings = []

    def rewrite(node):
        if isinstance(node, list):
            for child in node:
                rewrite(child)
        elif isinstance(node, dict):
            kind = node.get("t")
            if kind in {"Link", "Image"}:
                target = node["c"][2]
                url = target[0]
                absolute = urljoin(page_url, url)
                parts = urlsplit(absolute)
                if parts.scheme not in {"https", "http", "mailto"}:
                    target[0] = "#"
                elif not url.startswith("#"):
                    if save_asset and absolute not in copied:
                        copied[absolute] = save_asset(absolute)
                    target[0] = (
                        copied.get(absolute)
                        or (parts.path if parts.hostname == "microclub.ch" and ARTICLE_URL.fullmatch(parts.path)
                            and not parts.query and not parts.fragment else absolute)
                    )
            elif kind == "Header":
                if comment:
                    node.update(t="Para", c=[{"t": "Strong", "c": node["c"][2]}])
                else:
                    headings.append(node["c"])
            rewrite(node.get("c"))

    rewrite(document["blocks"])
    # Le titre de page Hugo occupe déjà le niveau 1. Décaler la hiérarchie
    # entière si WordPress utilise ce niveau dans le corps de l’article.
    if any(heading[0] == 1 for heading in headings):
        for heading in headings:
            heading[0] = min(heading[0] + 1, 6)
    text = run("pandoc", "-f", "json", "-t", "markdown-raw_html-header_attributes-link_attributes",
               "--wrap=none", input=json.dumps(document), capture=True).strip()
    if re.search(r"\{\{[<%]", text):
        raise ValueError(f"Instruction Hugo présente dans le texte importé : {page_url}")
    return text


def import_article(path, identifier, root, files):
    match = ARTICLE_URL.fullmatch(path)
    if not match:
        raise ValueError(f"URL d’article inattendue : {path}")
    year, month, day, source_slug = match.groups()
    date(int(year), int(month), int(day))
    if source_slug in {".", ".."}:
        raise ValueError(f"Slug d’article invalide : {source_slug}")
    fields = dict(_embed="author,wp:featuredmedia,wp:term",
                  _fields="id,slug,link,date,modified,title,content,featured_media,_links,_embedded")
    if identifier:
        post = wordpress(f"posts/{identifier}", **fields)
    else:
        matches = wordpress("posts", slug=source_slug, **fields)
        if len(matches) != 1:
            raise ValueError(f"Article WordPress introuvable : {path}")
        post = matches[0]
    link = urlsplit(post["link"])
    if (link.hostname != "microclub.ch" or permalink(link.path) != path
            or unquote(post["slug"]) != source_slug):
        raise ValueError(f"Article WordPress différent du lien RSS : {path}")
    title = unescape(post["title"]["rendered"])
    slug = hugo_slug(title, source_slug)
    hugo_url = f"/{year}/{month}/{day}/{slug}/"
    bundle = root / "content" / "articles" / year / month / day / slug
    index = bundle / "index.md"
    if bundle.exists() or bundle.with_name(f"{slug}.md").exists() or index in files:
        raise ValueError(f"Le chemin d’import existe déjà : {bundle.relative_to(root)}")
    embedded = post.get("_embedded", {})
    terms = [term for group in embedded.get("wp:term", []) for term in group]
    metadata = {
        "title": title,
        "date": post["date"],
        "lastmod": post["modified"],
        "author": unescape(embedded.get("author", [{}])[0].get("name", "")),
        "categories": [unescape(term["name"]) for term in terms if term.get("taxonomy") == "category"],
        "tags": [unescape(term["name"]) for term in terms if term.get("taxonomy") == "post_tag"],
        "url": hugo_url,
        "wordpress_id": post["id"],
        "comment_count": 0,
    }
    if hugo_url != path:
        metadata["aliases"] = [path]
    if post.get("featured_media"):
        media = embedded.get("wp:featuredmedia", [{}])[0].get("source_url")
        if not media:
            media = wordpress(f"media/{post['featured_media']}", _fields="source_url")["source_url"]
        metadata["featureimage"] = asset(media, post["link"], files, bundle, featured=True) or media
    content = markdown(post["content"]["rendered"], post["link"],
                       lambda url: asset(url, post["link"], files, bundle))
    if not metadata["title"].strip() or not content:
        raise ValueError(f"Titre ou contenu WordPress vide : {path}")
    files[index] = f"---\n{yaml_header(metadata)}---\n\n{content}\n".encode()
    print(f"Article : {metadata['title']}")
    return index


def comment_date(published):
    return (f"{published.day} {MONTHS[published.month - 1]} "
            f"{published.year} à {published:%H:%M}")


def add_comments(file, items, files):
    original = files[file].decode() if file in files else file.read_text(encoding="utf-8")
    metadata, body, header = front_matter(original)
    section = COMMENT_SECTION.search(body)
    existing = body[section.end():] if section else ""
    legacy = set(re.findall(r"^### (.+)$", existing, re.M))
    additions = []
    for item in sorted(items, key=lambda item: parsedate_to_datetime(item.findtext("pubDate"))):
        link = source_link(item)
        fragment = link.fragment
        if not re.fullmatch(r"comment-\d+", fragment):
            raise ValueError(f"Identifiant de commentaire inattendu : {link.geturl()}")
        if re.search(rf"(?<![\w-]){fragment}(?![\w-])", existing):
            continue
        author = " ".join(unescape(item.findtext(RSS_AUTHOR, "")).split()) or "Anonyme"
        published = parsedate_to_datetime(item.findtext("pubDate"))
        local_time = published.astimezone(ZONE)
        # Les anciens imports n’ont pas d’identifiant. Certains ont une heure fixe UTC+1.
        legacy_times = (local_time, published.astimezone(timezone(timedelta(hours=1))), published)
        headings = {f"{author} — {comment_date(when)}" for when in legacy_times}
        matched = next((heading for heading in headings if heading in legacy), None)
        if matched:
            legacy.remove(matched)
            continue
        html = item.findtext(RSS_CONTENT)
        if not html:
            raise ValueError(f"Commentaire RSS incomplet : {link.geturl()}")
        content = markdown(html, link.geturl(), comment=True)
        if not content:
            raise ValueError(f"Commentaire RSS vide : {link.geturl()}")
        author = re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", author)
        additions.append(f'<a id="{fragment}"></a>\n\n### {author} — {comment_date(local_time)}\n\n{content}')
        print(f"Commentaire : {link.geturl()}")
    if not additions:
        return
    if section is None:
        body = body.rstrip() + "\n\n## Commentaires\n"
    elif not existing.strip():
        body = body[:section.start()] + "## Commentaires\n"
    count = max(int(metadata.get("comment_count", 0)), len(re.findall(r"^### ", existing, re.M)))
    count_line = f"comment_count: {count + len(additions)}"
    if re.search(r"^comment_count:", header, re.M):
        header = re.sub(r"^comment_count:.*$", count_line, header, flags=re.M)
    else:
        header = f"{header}\n{count_line}".strip()
    body = body.rstrip() + "\n\n" + "\n\n".join(additions) + "\n"
    files[file] = f"---\n{header}\n---\n{body}".encode()


class AgendaHTML(HTMLParser):
    """Recueille les lignes visibles du programme et les liens qu’elles contiennent."""

    def __init__(self, html):
        super().__init__()
        self.blocks = []
        self.block = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if self.block is None and tag in {"p", "li", "h2", "h3", "h4", "tr"}:
            self.block = (tag, [], [], False)
        elif self.block:
            _, text, links, struck = self.block
            if tag == "a" and (href := dict(attrs).get("href")):
                links.append(href)
            elif tag in {"br", "td", "th"}:
                text.append(" ")
            elif tag in {"del", "s", "strike"} and not struck:
                self.block = (*self.block[:3], True)

    def handle_data(self, data):
        if self.block is not None:
            self.block[1].append(data)

    def handle_endtag(self, tag):
        if self.block is not None and self.block[0] == tag:
            _, text, links, struck = self.block
            self.blocks.append((" ".join("".join(text).split()), links, struck))
            self.block = None


def comparable(text):
    return unicodedata.normalize("NFKC", text).casefold().replace("’", "'").strip()


def agenda_events():
    agenda_url = urljoin(BASE, "agenda/")
    try:
        pages = wordpress("pages", slug="agenda", _fields="slug,link,content")
    except (OSError, ValueError):
        pages = []
    if len(pages) == 1 and pages[0]["slug"] == "agenda" and pages[0]["link"] == agenda_url:
        html = pages[0]["content"]["rendered"]
    else:
        html = fetch(agenda_url).decode("utf-8")
    blocks = AgendaHTML(html).blocks
    start = next((i for i, (text, _, _) in enumerate(blocks)
                  if text.casefold().startswith("prochaines conférences")), None)
    if start is None:
        raise ValueError("Agenda : section des prochaines conférences introuvable.")
    year, location, events = None, None, {}
    for text, links, struck in blocks[start + 1:]:
        if text.casefold().startswith("conférences précédentes"):
            break
        if heading := re.fullmatch(r"Agenda du Microclub\s+(\d{4})", text, re.I):
            year = int(heading[1])
        if year is None and text.casefold().startswith("lieu") and links:
            room = re.search(r"\b[A-Z]{2,4}\s+\d\s+\d{4}\b", text)
            if room:
                location = {"name": room[0], "url": urljoin(agenda_url, links[0])}
        row = re.fullmatch(r"([^\d]*?)(\d{1,2})[./](\d{1,2})[./](\d{4})\s*[:–-]?\s*(.+)", text)
        if not row:
            continue
        marker, day, month, printed_year, title = row.groups()
        printed = date(int(printed_year), int(month), int(day))
        event_day = date(year, printed.month, printed.day) if year else printed
        status = "confirmed"
        if struck or re.search(r"annul[ée]|report[ée]|déplac[ée]", f"{marker} {title}", re.I):
            status = "canceled"
        elif re.search(r"à confirmer|provisoire", f"{marker} {title}", re.I):
            status = "tobeconfirmed"
        title, separator, speaker = title.rpartition(" par ")
        if not separator:
            title, speaker = speaker, ""
        event = {"status": status, "title": title}
        if speaker:
            event["speaker"] = speaker
        if location:
            event["location"] = location
        if links:
            event["links"] = [urljoin(agenda_url, link) for link in links]
        if event_day in events and events[event_day] != (printed, event):
            raise ValueError(f"Agenda : plusieurs séances différentes pour le {event_day}.")
        events[event_day] = (printed, event)
    if not events:
        raise ValueError("Agenda : aucune ligne de séance reconnue.")
    return events


def update_agenda(root, files):
    path = root / AGENDA
    original = path.read_text(encoding="utf-8")
    header, *blocks = re.split(r"(?=^    - date: )", original, flags=re.M)
    sessions = yaml.safe_load(original)["events"]
    if len(sessions) != len(blocks):
        raise ValueError(f"Format inattendu : {AGENDA}")
    local = [(str(session["date"]).replace(" ", "T"), session, block)
             for session, block in zip(sessions, blocks)]
    updated = {key: block for key, _, block in local}
    if len(updated) != len(local):
        raise ValueError("Agenda Hugo : deux séances ont la même date et heure.")
    for day, (printed, remote) in agenda_events().items():
        matches = [(key, session) for key, session, _ in local if key.startswith(day.isoformat())]
        if day < datetime.now(ZONE).date():
            continue
        if day != printed and not (
            len(matches) == 1 and comparable(matches[0][1]["title"]) == comparable(remote["title"])
        ):
            print(f"Agenda : date ambiguë ({printed} sous {day.year}), séance ignorée.", file=sys.stderr)
            continue
        if len(matches) > 1:
            print(f"Agenda : plusieurs séances Hugo le {day}, aucune mise à jour.", file=sys.stderr)
            continue
        if matches:
            key, session = matches[0]
            merged = {**session, "status": remote["status"]}
            if comparable(remote["title"]) != comparable(session["title"]):
                merged["title"] = remote["title"]
            if "speaker" in remote:
                merged["speaker"] = remote["speaker"]
        else:
            key = f"{day}T19:00:00"
            session = None
            merged = {"date": key, **remote}
        if remote.get("links"):
            merged["links"] = list(dict.fromkeys([*(merged.get("links") or []), *remote["links"]]))
        if merged == session:
            continue
        merged["date"] = key
        record = yaml.safe_dump([merged], allow_unicode=True, sort_keys=False, width=120)
        updated[key] = "".join("    " + line for line in record.splitlines(keepends=True))
        print(f"Agenda : {day} — {remote['title']}")
    if updated != {key: block for key, _, block in local}:
        files[path] = (header + "".join(updated[key] for key in sorted(updated, reverse=True))).encode()


def plan(root):
    articles = feed("feed/")
    comments = feed("comments/feed/")
    by_url, by_id = local_content(root)
    files, pending = {}, {}
    for item in articles:
        path = permalink(source_link(item).path)
        identifier = source_post_id(item)
        if path not in by_url and identifier not in by_id:
            by_url[path] = import_article(path, identifier, root, files)
            if identifier:
                by_id[identifier] = by_url[path]
    for item in comments:
        path = permalink(source_link(item).path)
        identifier = source_post_id(item)
        file = by_id.get(identifier) or by_url.get(path)
        if file is None and ARTICLE_URL.fullmatch(path):
            file = by_url[path] = import_article(path, identifier, root, files)
            if identifier:
                by_id[identifier] = file
        if file is None:
            print(f"Commentaire ignoré : pas de page Hugo pour {path}", file=sys.stderr)
            continue
        pending.setdefault(file, []).append(item)
    for file, items in pending.items():
        add_comments(file, items, files)
    for file in tuple(files):
        if file.suffix == ".md" and file.is_relative_to(root / "content/articles"):
            ensure_thumbnail(file, root, files)
    update_agenda(root, files)
    return files


def fast_forward_local(commit):
    if run("git", "branch", "--show-current", capture=True).strip() != "main":
        print("Mise à jour locale reportée : la branche active n’est pas main.")
        return
    ahead, behind = map(int, run("git", "rev-list", "--left-right", "--count",
                                 f"HEAD...{commit}", capture=True).split())
    if ahead:
        print("Mise à jour locale reportée : main contient des commits locaux.")
        return
    if not behind:
        return
    # La prévisualisation peut avoir avancé Blowfish. Un écart dans son
    # checkout ne bloque pas l’avance de main ; une modification indexée, si.
    if (run("git", "status", "--porcelain", "--ignore-submodules=all", capture=True).strip()
            or run("git", "diff", "--cached", "--name-only", "--ignore-submodules=none", capture=True).strip()):
        print("Mise à jour locale reportée : la copie de travail contient des changements.")
        return
    try:
        run("git", "-c", "submodule.recurse=false", "merge", "--ff-only", "--no-autostash", commit)
    except subprocess.CalledProcessError:
        print("Impossible d’avancer main localement ; la copie de travail a été conservée.",
              file=sys.stderr)


def theme_versions(root):
    pinned = run("git", "rev-parse", f"HEAD:{THEME}", cwd=root, capture=True).strip()
    config = f"submodule.{THEME}"
    url = run("git", "config", "-f", ".gitmodules", "--get", f"{config}.url",
              cwd=root, capture=True).strip()
    branch = run("git", "config", "-f", ".gitmodules", "--get", f"{config}.branch",
                 cwd=root, capture=True).strip()
    latest = run("git", "ls-remote", "--exit-code", url, f"refs/heads/{branch}",
                 cwd=root, capture=True).split()[0]
    return pinned, latest


def publish():
    git_dir = Path(run("git", "rev-parse", "--absolute-git-dir", capture=True).strip())
    with (git_dir / "microclub-auto-update.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Une synchronisation est déjà en cours.")
            return
        run("git", "fetch", "origin", REMOTE_BRANCH)
        base = run("git", "rev-parse", "FETCH_HEAD", capture=True).strip()
        # La publication utilise exclusivement le contenu de GitHub et de cette exécution.
        with tempfile.TemporaryDirectory(prefix="microclub-sync-") as temporary:
            work = Path(temporary) / "site"
            run("git", "worktree", "add", "--detach", "--quiet", str(work), base)
            try:
                files = plan(work)
                pinned, latest = theme_versions(work)
                changed = [str(path.relative_to(work)) for path in files]
                if files or pinned != latest:
                    for path, data in files.items():
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                    run("git", "submodule", "update", "--remote", "--init", "--recursive",
                        "--depth", "1", "--", str(THEME), cwd=work)
                    checked_out = run("git", "rev-parse", "HEAD", cwd=work / THEME, capture=True).strip()
                    if pinned != checked_out:
                        print(f"Blowfish : {pinned[:12]} → {checked_out[:12]}")
                        changed.append(str(THEME))
                if changed:
                    run("hugo", "build", "--environment", "production", "--destination",
                        str(Path(temporary) / "public"), cwd=work)
                    run("git", "add", "--", *changed, cwd=work)
                    run("git", "diff", "--cached", "--check", cwd=work)
                    message = COMMIT_MESSAGE if files else "Met à jour le thème Blowfish"
                    run("git", "commit", "-m", message, cwd=work)
                    run("git", "push", "origin", f"HEAD:{REMOTE_BRANCH}", cwd=work)
                    base = run("git", "rev-parse", "HEAD", cwd=work, capture=True).strip()
                    print(f"Publié sur GitHub : {base[:12]}")
                else:
                    print("Aucune nouveauté à publier.")
            finally:
                run("git", "worktree", "remove", "--force", str(work))
        fast_forward_local(base)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="Compare avec la copie locale sans la modifier ni publier.")
    args = parser.parse_args()
    try:
        if args.dry_run:
            files = plan(ROOT)
            for path in sorted(files):
                print(f"  {path.relative_to(ROOT)}")
            pinned, latest = theme_versions(ROOT)
            if pinned != latest:
                print(f"  {THEME} : {pinned[:12]} → {latest[:12]}")
            print(f"Simulation : {len(files) + (pinned != latest)} changement(s).")
        else:
            publish()
    except (OSError, ValueError, KeyError, ElementTree.ParseError, yaml.YAMLError,
            subprocess.SubprocessError) as error:
        print(f"Synchronisation Microclub : {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
