"""
filing_presentations.py — find the newest investor presentation PDF on a company page.

The page can be an HTML investor page or an RSS presentation feed such as the
`/rss/presentation.aspx` feed that Q4-hosted investor sites publish.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

import requests

from filing_http import download_bytes, sec_user_agent

MAX_DATE_PROBES = 6

_PRESENTATION = re.compile(r"(?i)presentation|(?<![a-z])deck(?![a-z])|(?<![a-z])pptx?(?![a-z])|(?<![a-z])slides?(?![a-z])")
_NOT_PRESENTATION = re.compile(
    r"(?i)fact[\s_-]*sheets?|2[\s_-]*pager|transcript|press[\s_-]*release|news[\s_-]*release|"
    r"financial[\s_-]*statements?|md&a|(?<![a-z])mda(?![a-z])|(?<![a-z])aif(?![a-z])|"
    r"handbook|circular|proxy|policy|faq|offering[\s_-]*document|annual[\s_-]*report|"
    r"technical[\s_-]*report|10-[kq]|40-f|pfic"
)
_TRANSLATION = re.compile(r"(?i)chinese|fran[cç]ais|french|espa[nñ]ol|spanish|(?<![a-z])(cn|fr)(?![a-z])")

_CHALLENGE = re.compile(r"(?i)<title>\s*(one moment, please|just a moment|attention required)")

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_YEAR = r"(20[0-4]\d)"


@dataclass(frozen=True)
class Presentation:
    url: str
    title: str
    dated: date | None = None
    position: int = 0
    stamp: float = 0.0


def _safe_date(year: int, month: int, day: int = 1) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _month(name: str) -> int:
    return _MONTHS[name[:3].lower()]


def find_date(text: str) -> date | None:
    """Best date written in a title or file name."""
    text = unquote(text)
    # Drop CDN hashes such as 6b130a602b2ae3870fa06550_ and UUID folders.
    text = re.sub(r"(?i)\b[0-9a-f]{8}-[0-9a-f-]{27}\b|\b[0-9a-f]{24}_", " ", text)
    flat = re.sub(r"[_\s]+", " ", text)

    patterns: list[tuple[str, Callable[[re.Match], date | None]]] = [
        (rf"(?<!\d){_YEAR}[-./ ](0?[1-9]|1[0-2])[-./ ](0?[1-9]|[12]\d|3[01])(?!\d)",
         lambda m: _safe_date(int(m[1]), int(m[2]), int(m[3]))),
        (rf"(?<!\d)(0?[1-9]|1[0-2])[-./](0?[1-9]|[12]\d|3[01])[-./]{_YEAR}(?!\d)",
         lambda m: _safe_date(int(m[3]), int(m[1]), int(m[2]))),
        (rf"(?i)(?<![a-z]){_MONTH}[-. ]*(0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?[,.\- ]+{_YEAR}(?!\d)",
         lambda m: _safe_date(int(m[3]), _month(m[1]), int(m[2]))),
        (rf"(?i)(?<!\d)(0?[1-9]|[12]\d|3[01])[-. ]*{_MONTH}[-. ]*{_YEAR}(?!\d)",
         lambda m: _safe_date(int(m[3]), _month(m[2]), int(m[1]))),
        (rf"(?i)(?<![a-z]){_MONTH}[-., ]*{_YEAR}(?!\d)",
         lambda m: _safe_date(int(m[2]), _month(m[1]))),
        (rf"(?i){_YEAR}[-. ]+{_MONTH}(?![a-z])",
         lambda m: _safe_date(int(m[1]), _month(m[2]))),
        (rf"(?<!\d){_YEAR}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)",
         lambda m: _safe_date(int(m[1]), int(m[2]), int(m[3]))),
        (rf"(?<!\d){_YEAR}[-./ ]?(0[1-9]|1[0-2])(?!\d)",
         lambda m: _safe_date(int(m[1]), int(m[2]))),
        (rf"(?i)(?<![a-z])q([1-4])[-. ]*{_YEAR}(?!\d)",
         lambda m: _safe_date(int(m[2]), int(m[1]) * 3)),
        (rf"(?i){_YEAR}[-. ]*q([1-4])(?!\d)",
         lambda m: _safe_date(int(m[1]), int(m[2]) * 3)),
        (rf"(?i)(?<![a-z]){_MONTH}[-. ]?(2\d)(?!\d)",
         lambda m: _safe_date(2000 + int(m[2]), _month(m[1]))),
        (rf"(?<!\d){_YEAR}(?!\d)", lambda m: _safe_date(int(m[1]), 1)),
    ]
    for pattern, build in patterns:
        found = [value for match in re.finditer(pattern, flat) if (value := build(match))]
        if found:
            return max(found)
    return None


def _normalize(base: str, href: str) -> str:
    parts = urlsplit(urljoin(base, href.strip()))
    scheme = "https" if parts.scheme == "http" and parts.netloc.endswith("q4cdn.com") else parts.scheme
    return urlunsplit((scheme, parts.netloc, parts.path, parts.query, ""))


def is_pdf(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and parts.path.lower().endswith(".pdf")


def _file_name(url: str) -> str:
    return unquote(urlsplit(url).path.rsplit("/", 1)[-1])


class _PageParser(HTMLParser):
    """Links with their text and the text that came just before them."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []
        self._before: list[str] = []
        self._context = ""
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            return
        values = dict(attrs)
        if tag == "a":
            self._close()
            href = values.get("href")
            if href:
                self._href = href
                self._text = [values.get("title") or "", values.get("aria-label") or ""]
                self._context = " ".join(self._before)[-160:]
        elif tag == "img" and self._href is not None and values.get("alt"):
            self._text.append(values["alt"] or "")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._href is not None:
            self._text.append(data)
        elif data.strip():
            self._before.append(" ".join(data.split()))
            self._before = self._before[-8:]

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
        elif tag == "a":
            self._close()

    def _close(self) -> None:
        if self._href is None:
            return
        text = " ".join(" ".join(self._text).split())
        self.links.append((self._href, text, self._context))
        self._href = None
        self._text = []
        self._before = []


def _links(page_url: str, html: str) -> list[tuple[str, str, str]]:
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    parser._close()
    merged: dict[str, tuple[str, str]] = {}
    for href, text, context in parser.links:
        url = _normalize(page_url, href)
        if url in merged:
            prior_text, prior_context = merged[url]
            better = len(text) > len(prior_text)
            if bool(_PRESENTATION.search(text)) != bool(_PRESENTATION.search(prior_text)):
                better = bool(_PRESENTATION.search(text))
            merged[url] = (text if better else prior_text, prior_context)
        else:
            merged[url] = (text, context)
    return [(url, text, context) for url, (text, context) in merged.items()]


def _is_presentation(url: str, text: str, context: str, dedicated_page: bool) -> bool:
    name = _file_name(url)
    folder = unquote(urlsplit(url).path.rsplit("/", 1)[0])
    lead = text[:40]
    if _PRESENTATION.search(name):
        return True
    if _NOT_PRESENTATION.search(name) or _NOT_PRESENTATION.search(lead):
        return False
    if _PRESENTATION.search(text) or _PRESENTATION.search(folder):
        return True
    # An unlabeled PDF on a presentations page, titled by the text above it.
    return dedicated_page and bool(_PRESENTATION.search(context)) and not _NOT_PRESENTATION.search(context)


def _dated(url: str, text: str) -> date | None:
    name = _file_name(url)
    from_name = find_date(name)
    from_text = find_date(text)
    candidates = [value for value in (from_name, from_text) if value]
    if candidates:
        return max(candidates)
    folder = urlsplit(url).path.rsplit("/", 1)[0]
    match = re.search(rf"/{_YEAR}/(0[1-9]|1[0-2])(?:/|$)", folder)
    return _safe_date(int(match[1]), int(match[2])) if match else None


def _title(url: str, text: str) -> str:
    if len(text) >= 12 and text.lower() not in {"download presentation", "view presentation"}:
        return text[:300]
    return re.sub(r"(?i)^[0-9a-f]{24}_", "", _file_name(url))[:300]


def html_candidates(page_url: str, html: str) -> list[Presentation]:
    dedicated = bool(_PRESENTATION.search(urlsplit(page_url).path))
    found: list[Presentation] = []
    for position, (url, text, context) in enumerate(_links(page_url, html)):
        if not is_pdf(url) or not _is_presentation(url, text, context, dedicated):
            continue
        label = text or context[-50:]
        if _TRANSLATION.search(_file_name(url)) or _TRANSLATION.search(label):
            continue
        found.append(Presentation(url, _title(url, text), _dated(url, text), position))
    return found


def detail_pages(page_url: str, html: str) -> list[Presentation]:
    """Same-site HTML pages for one dated presentation, used when the PDF is one click away."""
    host = urlsplit(page_url).netloc
    found: list[Presentation] = []
    for position, (url, text, _context) in enumerate(_links(page_url, html)):
        parts = urlsplit(url)
        if is_pdf(url) or parts.netloc != host or parts.query or url.rstrip("/") == page_url.rstrip("/"):
            continue
        slug = unquote(parts.path.rstrip("/").rsplit("/", 1)[-1])
        if not _PRESENTATION.search(slug) or _NOT_PRESENTATION.search(slug):
            continue
        dated = find_date(f"{text} {slug}")
        if dated:
            found.append(Presentation(url, text or slug, dated, position))
    return found


def is_feed(payload: bytes) -> bool:
    head = payload[:500].lstrip().lower()
    return head.startswith(b"<?xml") or head.startswith(b"<rss") or b"<rss" in head


def feed_candidates(page_url: str, payload: bytes) -> list[Presentation]:
    root = ET.fromstring(payload)
    found: list[Presentation] = []
    for position, item in enumerate(root.iter("item")):
        title = " ".join((item.findtext("title") or "").split())
        published: datetime | None = None
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            pass
        parser = _PageParser()
        parser.feed(item.findtext("description") or "")
        parser._close()
        hrefs = [href for href, _text, _context in parser.links]
        enclosure = item.find("enclosure")
        if enclosure is not None and enclosure.get("url"):
            hrefs.append(enclosure.get("url") or "")
        hrefs.append(item.findtext("link") or "")
        for href in hrefs:
            url = _normalize(page_url, href)
            if href and is_pdf(url):
                dated = published.date() if published else find_date(f"{title} {_file_name(url)}")
                stamp = published.timestamp() if published else 0.0
                found.append(Presentation(url, title or _file_name(url), dated, position, stamp))
                break
    return found


def newest(candidates: list[Presentation]) -> Presentation | None:
    """Latest date wins; on a tie the link that appears first on the page wins."""
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda item: (-(item.dated or date.min).toordinal(), -item.stamp, item.position),
    )


def last_modified(url: str) -> datetime | None:
    try:
        response = requests.head(url, headers={"User-Agent": sec_user_agent()}, timeout=20, allow_redirects=True)
        value = response.headers.get("Last-Modified") if response.ok else None
        return parsedate_to_datetime(value).astimezone(timezone.utc) if value else None
    except (requests.RequestException, TypeError, ValueError):
        return None


def with_probed_dates(
    candidates: list[Presentation], probe: Callable[[str], datetime | None] = last_modified
) -> list[Presentation]:
    """Date undated files, and break ties at the top, with the server's Last-Modified."""
    top = newest(candidates)
    if top is None or len(candidates) == 1:
        return candidates
    undated = [item for item in candidates if item.dated is None]
    tied = [item for item in candidates if top.dated and item.dated == top.dated]
    to_probe = undated[:MAX_DATE_PROBES] + (tied[:MAX_DATE_PROBES] if len(tied) > 1 else [])
    updates: dict[str, Presentation] = {}
    for item in to_probe:
        modified = probe(item.url)
        if modified:
            updates[item.url] = replace(item, dated=item.dated or modified.date(), stamp=modified.timestamp())
    return [updates.get(item.url, item) for item in candidates]


def _fetch_page(url: str) -> bytes:
    payload, _content_type = download_bytes(url, sec=False)
    return payload


def find_newest_presentation(
    page_url: str,
    fetch: Callable[[str], bytes] = _fetch_page,
    probe: Callable[[str], datetime | None] = last_modified,
) -> Presentation | None:
    payload = fetch(page_url)
    if is_feed(payload):
        return newest(feed_candidates(page_url, payload))
    html = payload.decode("utf-8", errors="replace")
    if _CHALLENGE.search(html[:5000]):
        raise ValueError("the site answered with a browser check page")
    candidates = with_probed_dates(html_candidates(page_url, html), probe)
    best = newest(candidates)
    detail = newest(detail_pages(page_url, html))
    if detail and (best is None or (detail.dated or date.min) > (best.dated or date.min)):
        inner = fetch(detail.url).decode("utf-8", errors="replace")
        pdfs = [
            Presentation(url, detail.title, detail.dated, position)
            for position, (url, text, _context) in enumerate(_links(detail.url, inner))
            if is_pdf(url) and not _NOT_PRESENTATION.search(_file_name(url))
        ]
        if pdfs:
            return pdfs[0]
    return best
