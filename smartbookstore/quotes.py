import re
from .models import BookstoreError

WORD = re.compile(r"[a-z0-9']+")


class QuoteFinder:
    def __init__(self, catalog, bookRag):
        self.catalog = catalog
        self.bookRag = bookRag
        self.norm = {}

    def normalized(self, book, text):
        hit = self.norm.get(book.bookId)
        if hit and hit[0] == len(text):
            return hit[1], hit[2]
        chunks = self.bookRag.chunks(text)
        norm = [" ".join(WORD.findall(c.lower())) for c in chunks]
        self.norm[book.bookId] = (len(text), chunks, norm)
        return chunks, norm

    def exactIn(self, needle, chunks, norm):
        keep = len(needle)
        for i, n in enumerate(norm):
            if needle in n:
                return chunks[i]
            if i and needle in norm[i - 1][-keep:] + " " + n[:keep]:
                return chunks[i - 1] + " " + chunks[i]
        return None

    def find(self, quote, limit=5):
        words = WORD.findall(str(quote).lower())
        if len(words) < 3:
            raise BookstoreError("Type at least 3 words of the quote.")
        needle = " ".join(words)
        exact, similar, searched = [], [], 0
        for book in self.catalog.loadBooks():
            text = self.catalog.readText(book)
            if not text:
                continue
            searched += 1
            chunks, norm = self.normalized(book, text)
            passage = self.exactIn(needle, chunks, norm)
            if passage:
                exact.append({"book": book, "passage": passage, "exact": True})
                continue
            hits = self.bookRag.search(book.bookId, text, quote, top=1)
            if hits and hits[0][0] >= 0.8:
                similar.append((hits[0][0], {"book": book, "passage": hits[0][1], "exact": False}))
        if not searched:
            raise BookstoreError("No book texts are downloaded yet. Run: python -m smartbookstore.fetch_texts")
        similar.sort(key=lambda s: -s[0])
        return (exact + [s for _, s in similar])[:limit]
