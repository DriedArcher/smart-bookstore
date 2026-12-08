import json
import sys
import urllib.parse
import urllib.request
import cv2
import numpy as np
from . import config, seed
from .catalog import BookCatalog

SEARCH = "https://openlibrary.org/search.json?"
COVER = "https://covers.openlibrary.org/b/id/{}-L.jpg"
HEADERS = {"User-Agent": "SmartBookstore/1.0 (class project)"}


def getBytes(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def findCoverId(title, author):
    query = urllib.parse.urlencode({"title": title, "author": author, "limit": 5, "fields": "title,cover_i"})
    data = json.loads(getBytes(SEARCH + query))
    for doc in data.get("docs", []):
        if doc.get("cover_i"):
            return doc["cover_i"]
    return None


def downloadCover(book):
    coverId = findCoverId(book.title, book.author)
    if coverId is None:
        return False
    raw = getBytes(COVER.format(coverId))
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
    for b in books:
        try:
            ok = downloadCover(b)
        except Exception as e:
            print(f"  skipped {b.title}: {e}")
            ok = False
        print(("real cover  " if ok else "kept generated  ") + b.title)
        done += 1 if ok else 0
    print(f"\n{done} of {len(books)} books now have a real cover.")


if __name__ == "__main__":
    sys.exit(main())
