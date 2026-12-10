import math
import os
import re
from . import config

STOP = set("""a an the is are was were be been am do does did have has had i you he she it we they me my your our their
what when where who whom which why how can could would should will shall may might to of in on at for from by with about
into over under again further then once here there all any both each few more most other some such no nor not only own same
so than too very and or but if as until while this that these those please tell us""".split())


def keywords(text):
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP and len(w) > 1]


def stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)]
    return w


class RAGEngine:
    def __init__(self, catalog=None):
        self.catalog = catalog
        self._model = None
        self._indexed_docs = None
        self._vectors = None

    def loadDocs(self):
        passages = []
        kb = config.DATA / "kb"
        if kb.exists():
            for f in sorted(kb.glob("*.txt")):
                text = f.read_text(encoding="utf-8")
                for para in re.split(r"\n\s*\n", text):
                    para = para.strip()
                    if para:
                        passages.append((f.name, para))
        if self.catalog is not None:
            for b in self.catalog.loadBooks():
                passages.append(("catalog", f"{b.title} by {b.author}. Category: {b.category}. Published {b.year}. "
                                            f"Price ${b.price:.2f}. {b.description}"))
        return passages

    def _tokens(self, text):
        return {stem(w) for w in keywords(text)}

    def _semanticSearch(self, text, docs):
        # Load embeddings only when semantic retrieval is enabled.
        if not docs:
            return []
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer("all-MiniLM-L6-v2")

        # Refresh the cached vectors whenever bookstore data changes.
        if docs != self._indexed_docs:
            self._vectors = self._model.encode(
                [passage for _, passage in docs], normalize_embeddings=True)
            self._indexed_docs = list(docs)

        # Normalized dot product is cosine similarity.
        query = self._model.encode(text, normalize_embeddings=True)
        scores = self._vectors @ query
        ranked = sorted(zip(scores, docs), key=lambda item: -item[0])
        return [doc for score, doc in ranked[:3] if score >= 0.40]

    def isLocalQuestion(self, text):
        q = self._tokens(text)
        if not q:
            return False, []
        docs = self.loadDocs()
        toks = [self._tokens(p) for _, p in docs]
        n = len(docs)
        df = {}
        for t in toks:
            for w in t:
                df[w] = df.get(w, 0) + 1
        idf = {w: math.log((n + 1) / (df.get(w, 0) + 0.5)) + 1 for w in q}
        total = sum(idf.values())
        scored = []
        for (name, para), t in zip(docs, toks):
            hit = sum(idf[w] for w in q if w in t)
            scored.append((hit / total, name, para))
        scored.sort(key=lambda s: -s[0])
        lexical = []
        if scored and scored[0][0] >= config.RAG_CUTOFF:
            lexical = [(n_, p) for s, n_, p in scored[:3]
                       if s >= config.RAG_CUTOFF * 0.6]

        # Disabled by default: preserve the original application behavior.
        if os.getenv("BOOKSTORE_SEMANTIC_RAG", "1") != "1":
            return bool(lexical), lexical

        try:
            semantic = self._semanticSearch(text, docs)
        except Exception:
            # Missing dependencies or model errors must not break keyword search.
            return bool(lexical), lexical

        # Combine results without duplicates, prioritizing keyword matches.
        merged = []
        for i in range(max(len(lexical), len(semantic))):
            for results in (lexical, semantic):
                if i < len(results) and results[i] not in merged:
                    merged.append(results[i])
        return bool(merged), merged[:3]

    def answerFromPassages(self, text, passages, llm):
        if llm is not None and llm.isOnline():
            context = "\n".join(p for _, p in passages)
            titles = ""
            if self.catalog is not None:
                titles = "\nBooks the store sells: " + "; ".join(b.title for b in self.catalog.loadBooks())
            return llm.ask("You are the assistant of a small online bookstore. Answer using ONLY the context below. "
                           "Only mention books from the list of books the store sells. Never name any other book or "
                           "author, and use no outside knowledge. If the context does not answer the question, say "
                           "the store files do not cover it. Be brief.\nContext:\n" + context + titles +
                           "\nQuestion: " + text)
        return passages[0][1]


class BookRAG:
    CHUNK_WORDS = 140
    MIN_COVERAGE = 0.4

    def __init__(self):
        self.cache = {}

    def chunks(self, text):
        out, cur, n = [], [], 0
        for para in re.split(r"\n\s*\n", text):
            words = para.split()
            if not words:
                continue
            if len(words) > self.CHUNK_WORDS * 1.5:
                if cur:
                    out.append(" ".join(cur))
                    cur, n = [], 0
                for i in range(0, len(words), self.CHUNK_WORDS):
                    out.append(" ".join(words[i:i + self.CHUNK_WORDS]))
                continue
            cur.append(para.strip())
            n += len(words)
            if n >= self.CHUNK_WORDS:
                out.append(" ".join(cur))
                cur, n = [], 0
        if cur:
            out.append(" ".join(cur))
        return out

    def index(self, key, text):
        hit = self.cache.get(key)
        if hit and hit[0] == len(text):
            return hit[1], hit[2], hit[3]
        chunks = self.chunks(text)
        toks = [{stem(w) for w in keywords(c)} for c in chunks]
        df = {}
        for t in toks:
            for w in t:
                df[w] = df.get(w, 0) + 1
        self.cache[key] = (len(text), chunks, toks, df)
        return chunks, toks, df

    def search(self, key, text, question, top=3):
        q = {stem(w) for w in keywords(question)}
        if not q or not text.strip():
            return []
        chunks, toks, df = self.index(key, text)
        n = len(chunks)
        idf = {w: math.log((n + 1) / (df.get(w, 0) + 0.5)) + 1 for w in q}
        total = sum(idf.values())
        scored = []
        for c, t in zip(chunks, toks):
            hit = sum(idf[w] for w in q if w in t)
            if hit:
                scored.append((hit / total, c))
        scored.sort(key=lambda s: -s[0])
        return [(s, c) for s, c in scored[:top] if s >= self.MIN_COVERAGE]
