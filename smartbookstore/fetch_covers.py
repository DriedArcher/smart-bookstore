import json
import sys
import urllib.parse
import ssl
import urllib.request
import cv2
import numpy as np
from . import config, seed
from .catalog import BookCatalog
from .gutenberg import IDS

SEARCH = "https://openlibrary.org/search.json?"
COVER = "https://covers.openlibrary.org/b/id/{}-L.jpg"
GOOGLE = "https://www.googleapis.com/books/v1/volumes?"
GUTENBERG = ["https://www.gutenberg.org/cache/epub/{0}/pg{0}.cover.medium.jpg",
             "https://www.gutenberg.org/cache/epub/{0}/pg{0}.cover.small.jpg"]
HEADERS = {"User-Agent": "SmartBookstore/1.0 (class project)"}


def sslContext():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


CONTEXT = sslContext()


def getBytes(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=CONTEXT) as r:
        return r.read()


def findCoverId(title, author):
    query = urllib.parse.urlencode({"title": title, "author": author, "limit": 5, "fields": "title,cover_i"})
    data = json.loads(getBytes(SEARCH + query))
    for doc in data.get("docs", []):
        if doc.get("cover_i"):
            return doc["cover_i"]
    return None


def findGoogleCover(title, author):
    query = urllib.parse.urlencode({"q": f"intitle:{title}+inauthor:{author}", "maxResults": 5, "printType": "books"}, safe=":+")
    data = json.loads(getBytes(GOOGLE + query))
    for item in data.get("items", []):
        links = item.get("volumeInfo", {}).get("imageLinks", {})
        url = links.get("thumbnail") or links.get("smallThumbnail")
        if url:
            return url.replace("http://", "https://").replace("zoom=1", "zoom=0")
    return None


def fetchRaw(book):
    try:
        coverId = findCoverId(book.title, book.author)
        if coverId is not None:
            raw = getBytes(COVER.format(coverId))
            img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is not None and min(img.shape[:2]) >= 80:
                return raw
    except Exception:
        pass
    try:
        url = findGoogleCover(book.title, book.author)
        if url:
            raw = getBytes(url)
            img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is not None and min(img.shape[:2]) >= 80:
                return raw
    except Exception:
        pass
    gid = IDS.get(book.title)
    if gid is None:
        return None
    for pattern in GUTENBERG:
        try:
            return getBytes(pattern.format(gid))
        except Exception:
            continue
    return None


def downloadCover(book):
    raw = fetchRaw(book)
    if raw is None:
        return False
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None or min(img.shape[:2]) < 80:
        return False
    h, w = img.shape[:2]
    if h > 600:
        img = cv2.resize(img, (int(w * 600 / h), 600), interpolation=cv2.INTER_AREA)
    dest = config.DATA / book.coverPath
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), img)
    return True


def main():
    seed.seedIfEmpty()
    books = BookCatalog().loadBooks()
    done = 0
    missing = []
    for b in books:
        try:
            ok = downloadCover(b)
        except Exception as e:
            print(f"  skipped {b.title}: {e}")
            ok = False
        print(("real cover  " if ok else "kept generated  ") + b.title)
        done += 1 if ok else 0
        if not ok:
            missing.append(b)
    print(f"\n{done} of {len(books)} books now have a real cover.")
    if missing:
        print("\nStill missing a real cover (id, title, author):")
        for b in missing:
            print(f"  {b.bookId}  {b.title}  -  {b.author}")
        print("\nAdd one with: python -m smartbookstore.set_cover <id> <image file>")


if __name__ == "__main__":
    sys.exit(main())
