import json
import re
import sys
import urllib.parse
import ssl
import urllib.request
from . import config, seed
from .catalog import BookCatalog
from .gutenberg import IDS

API = "https://gutendex.com/books?"
HEADERS = {"User-Agent": "SmartBookstore/1.0 (class project)"}


def sslContext():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


CONTEXT = sslContext()
START = re.compile(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.I | re.S)
END = re.compile(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG", re.I)


def getBytes(url, timeout=60):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=CONTEXT) as r:
        return r.read()


DIRECT = ["https://www.gutenberg.org/cache/epub/{0}/pg{0}.txt",
          "https://www.gutenberg.org/files/{0}/{0}-0.txt",
          "https://www.gutenberg.org/ebooks/{0}.txt.utf-8"]


def titleWords(title):
    return [w for w in re.findall(r"[a-z]+", title.lower()) if len(w) > 3][:2]


def matches(raw, title):
    head = raw[:6000].decode("utf-8", errors="replace").lower()
    return all(w in head for w in titleWords(title))


def fetchById(title):
    gid = IDS.get(title)
    if gid is None:
        return None
    for pattern in DIRECT:
        try:
            raw = getBytes(pattern.format(gid), 60)
        except Exception:
            continue
        if matches(raw, title):
            return raw
    return None


def findTextUrl(title, author):
    last = author.split()[-1]
    query = urllib.parse.urlencode({"search": f"{title} {last}"})
    data = json.loads(getBytes(API + query, 45))
    words = [w for w in re.findall(r"[a-z]+", title.lower()) if len(w) > 3]
    for item in data.get("results", []):
        name = item.get("title", "").lower()
        if words and not all(w in name for w in words[:2]):
            continue
        for kind, url in item.get("formats", {}).items():
            if kind.startswith("text/plain"):
                return url
    return None


def clean(raw):
    text = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").lstrip("﻿")
    m = START.search(text)
    if m:
        text = text[m.end():]
    m = END.search(text)
    if m:
        text = text[:m.start()]
    return text.strip()


def downloadText(book, catalog):
    raw = fetchById(book.title)
    if raw is None:
        url = findTextUrl(book.title, book.author)
        if not url:
            return False
        raw = getBytes(url)
    text = clean(raw)
    if len(text) < 2000:
        return False
    rel = f"books/{book.bookId}_text.txt"
    dest = config.DATA / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    book.textPath = rel
    catalog.saveBook(book)
    return True


def main():
    seed.seedIfEmpty()
    catalog = BookCatalog()
    books = catalog.loadBooks()
    done = 0
    for b in books:
        if catalog.textFile(b):
            print("already has text  " + b.title)
            done += 1
            continue
        try:
            ok = downloadText(b, catalog)
        except Exception as e:
            print(f"  skipped {b.title}: {e}")
            ok = False
        print(("downloaded  " if ok else "no text found  ") + b.title)
        done += 1 if ok else 0
    print(f"\n{done} of {len(books)} books now have full text.")


if __name__ == "__main__":
    sys.exit(main())
