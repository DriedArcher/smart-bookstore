import re
from . import config
from .filestore import FileStore
from .models import PAID, REJECTED, RC, VC, SU

ORDERS = "orders.txt"
ORDER_ITEMS = "order_items.txt"

MOODS = {
    "happy": ["happy", "great", "excited", "cheerful", "joy", "good mood"],
    "sad": ["sad", "down", "lonely", "depressed", "blue", "cry"],
    "stressed": ["stressed", "anxious", "overwhelmed", "tired", "burned out", "burnt out", "exhausted", "worried"],
    "bored": ["bored", "boring", "nothing to do"],
    "curious": ["curious", "learn", "wonder", "smart", "understand"],
    "romantic": ["romantic", "love", "romance", "date night"],
    "scared": ["scary", "spooky", "creepy", "halloween", "horror", "thrill"],
}
MOOD_CATEGORIES = {
    "happy": ["Humor", "Adventure"],
    "sad": ["Poetry", "Literature", "Romance"],
    "stressed": ["Humor", "Adventure"],
    "bored": ["Mystery", "Adventure", "Science Fiction"],
    "curious": ["Science", "History", "Science Fiction", "Philosophy"],
    "romantic": ["Romance", "Poetry"],
    "scared": ["Horror", "Mystery"],
}
REQUIRED_LEVEL = {"general": 1, "store": 1, "mood": 1, "account": 2, "savings": 3, "booklists": 4, "finance": 4}
DENIED = "No information is available for your account."
OFF_TOPIC = ("I can only help with the books in this store and how the store works. "
             "Try asking about a title, an author, a category, prices, or tell me what you feel like reading.")
NOT_CARRIED = "I could not find that in our catalog. Open Browse to see every book we have, or ask me for a recommendation."
GREETING = ("Hi! I can tell you about the books we have, recommend something for your mood, "
            "or explain how the store works. What would you like to know?")
SCOPE_WORDS = set("""book books read reading novel novels author authors writer story stories poem poems poetry genre
category categories price prices cost cheap cheapest expensive buy bought purchase order orders cart store shop
bookstore recommend recommendation recommendations suggest rating ratings rated review reviews comment comments stock
discount vip account balance funds deposit open hours shipping policy policies return refund fine fines warning
warnings suspended suspend customer customers visitor login register sign mood popular bestseller best top
available catalog title titles year published money afford broke cash pay paid enough""".split())
NO_MONEY = re.compile(r"\b(no|not enough|dont have|don't have|do not have|without|out of|run out|short on|can'?t afford|cannot afford|broke)\b.*\b(money|funds|cash|balance|credit)\b|\b(afford|broke|insufficient)\b", re.I)
NO_MONEY_QUERY = "purchase costs more than the account balance fine suspended funds request super user deposit"
GREETINGS = {"hi", "hello", "hey", "yo", "hola", "greetings", "thanks", "thank", "sup"}
AVAILABILITY = re.compile(r"\b(do you (have|sell|carry|stock)|is there|are there|have you got|is .+ available)\b", re.I)


class Recommender:
    def __init__(self, catalog, orders):
        self.catalog = catalog
        self.orders = orders

    def topThree(self, user):
        if user.type in (RC, VC):
            return self.personalTop(user, 3)
        return self.globalTop(3)

    def globalTop(self, n):
        return self.catalog.topByActivity(n)

    def personalTop(self, user, n):
        hist = self.orders.history(user.userId)
        if not hist:
            return self.globalTop(n)
        counts = {}
        for _, cat in hist:
            counts[cat] = counts.get(cat, 0) + 1
        favorites = [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:2]]
        seen = {b for b, _ in hist}
        picks = [b for b in self.catalog.booksInCategories(favorites)
                 if b.bookId not in seen and b.listStatus != "NO_ORDER"]
        result = picks[:n]
        if len(result) < n:
            have = {b.bookId for b in result}
            for b in self.globalTop(n + len(have) + len(seen)):
                if b.bookId not in have and b.bookId not in seen and len(result) < n:
                    result.append(b)
                    have.add(b.bookId)
        return result


class FinanceReport:
    def __init__(self, users, catalog):
        self.users = users
        self.catalog = catalog

    def data(self):
        orders = FileStore.readLines(ORDERS)
        items = FileStore.readLines(ORDER_ITEMS)
        paid = [o for o in orders if o[6] == PAID]
        fined = [o for o in orders if o[6] == REJECTED]
        paidIds = {o[0] for o in paid}
        byCat = {}
        for it in items:
            if it[0] in paidIds:
                b = self.catalog.getBook(it[1])
                if b:
                    byCat[b.category] = round(byCat.get(b.category, 0) + float(it[3]) * int(it[2]), 2)
        revenue = round(sum(float(o[5]) for o in paid), 2)
        discounts = round(sum(float(o[4]) for o in paid), 2)
        users = self.users.loadUsers()
        best = max(self.catalog.loadBooks(), key=lambda b: (b.purchaseCount, b.title), default=None)
        return {
            "revenue": revenue, "paidOrders": len(paid), "discounts": discounts,
            "fines": round(len(fined) * config.FINE, 2), "byCategory": byCat,
            "customers": sum(1 for u in users if u.type == RC), "vips": sum(1 for u in users if u.type == VC),
            "suspended": sum(1 for u in users if u.status == "SUSPENDED"),
            "best": best if best and best.purchaseCount > 0 else None,
        }

    def generate(self):
        d = self.data()
        lines = [f"Revenue: ${d['revenue']:.2f} from {d['paidOrders']} paid orders",
                 f"VIP discounts given: ${d['discounts']:.2f}",
                 f"Fines collected: ${d['fines']:.2f}",
                 f"Customers: {d['customers']} regular, {d['vips']} VIP, {d['suspended']} suspended"]
        if d["byCategory"]:
            cats = ", ".join(f"{c} ${v:.2f}" for c, v in sorted(d["byCategory"].items(), key=lambda kv: -kv[1]))
            lines.append("Revenue by category: " + cats)
        if d["best"]:
            lines.append(f"Best seller: {d['best'].title} ({d['best'].purchaseCount} sold)")
        return "\n".join(lines)


class MoodAdvisor:
    def __init__(self, catalog, llm, recommender):
        self.catalog = catalog
        self.llm = llm
        self.recommender = recommender

    def detectMood(self, text):
        t = text.lower()
        if self.llm is not None and self.llm.isOnline():
            label = self.llm.ask("Label the mood of this message with exactly one word from: " +
                                 ", ".join(MOODS) + ". Message: " + text).strip().lower()
            label = re.sub(r"[^a-z]", "", label)
            if label in MOODS:
                return label
        for mood, words in MOODS.items():
            if any(re.search(rf"\b{re.escape(w)}\b", t) for w in words):
                return mood
        return None

    def suggest(self, user, text):
        mood = self.detectMood(text)
        if mood is None:
            return "Tell me a bit more about how you feel or what you want to read."
        books = self.catalog.booksInCategories(MOOD_CATEGORIES[mood])
        skip = set(self.recommender.orders.purchasedBookIds(user.userId)) if user.type in (RC, VC) else set()
        books = [b for b in books if b.listStatus != "NO_ORDER" and b.bookId not in skip]
        if not books:
            books = [b for b in self.recommender.globalTop(6) if b.bookId not in skip][:3]
        lines = [f"For a {mood} mood, try:"]
        for b in books[:3]:
            rating = f", rated {b.avgRating:.1f}/5" if b.ratingCount else ""
            first = b.description.split(".")[0].strip()
            lines.append(f"- {b.title} by {b.author} ({b.category}{rating}). {first}." if first else
                         f"- {b.title} by {b.author} ({b.category}{rating}).")
        return "\n".join(lines)


CATEGORY_WORDS = {
    "Horror": ["horror", "scary", "spooky", "creepy", "gothic", "ghost", "vampire", "monster"],
    "Mystery": ["mystery", "mysteries", "detective", "crime", "whodunit", "sleuth"],
    "Science Fiction": ["science fiction", "sci-fi", "scifi", "sci fi", "futuristic", "aliens"],
    "Romance": ["romance", "romantic", "love story"],
    "Poetry": ["poetry", "poem", "poems", "poet"],
    "History": ["history", "historical"],
    "Humor": ["humor", "humour", "funny", "comedy", "comic", "lighthearted", "light hearted", "light"],
    "Adventure": ["adventure", "adventures", "exciting", "journey"],
    "Philosophy": ["philosophy", "philosophical"],
    "Science": ["science", "scientific"],
    "Literature": ["literature", "classic", "classics", "literary"],
}
ASKING = re.compile(r"\b(recommend|suggest|something|any|good|want|looking|like|enjoy|love|read|book|books|novel|"
                    r"novels|best|top|got|have|show|list|give)\b")
WROTE = re.compile(r"\b(who wrote|who authored|who is the author|author of|written by|writer of|who penned)\b")
BY = re.compile(r"\b(by|books|book|novels|works|wrote|written|titles|anything|author)\b")
CHEAP = re.compile(r"\b(cheapest|least expensive|lowest price|most affordable)\b")
PRICEY = re.compile(r"\b(most expensive|priciest|highest price|costliest)\b")
BEST = re.compile(r"\b(best rated|highest rated|top rated|best reviewed)\b")
CATS = re.compile(r"\b(categories|genres)\b")
COUNT = re.compile(r"\bhow many (books|titles)\b")
FILLER = set("the a an of and in".split())


def norm(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower().replace("'", "")))


class CatalogQA:
    def __init__(self, catalog, orders):
        self.catalog = catalog
        self.orders = orders

    def owned(self, user):
        if user.type in (RC, VC):
            return set(self.orders.purchasedBookIds(user.userId))
        return set()

    def findBook(self, t, books):
        for b in sorted(books, key=lambda b: -len(b.title)):
            title = norm(b.title)
            short = norm(b.title.split(":")[0])
            for cand in {title, short, re.sub(r"^the ", "", short)}:
                if cand and re.search(rf"\b{re.escape(cand)}\b", t):
                    return b
        words = set(t.split())
        for b in books:
            sig = [w for w in norm(b.title).split() if w not in FILLER and len(w) > 2]
            if len(sig) >= 2 and all(w in words for w in sig):
                return b
        return None

    def findAuthor(self, t, books):
        words = set(t.split())
        hits = []
        for b in books:
            name = norm(b.author)
            parts = name.split()
            if len(name) > 3 and (re.search(rf"\b{re.escape(name)}\b", t) or
                                  (parts and len(parts[-1]) > 3 and parts[-1] in words)):
                hits.append(b)
        return hits

    def category(self, t):
        best, size = None, 0
        for cat, words in CATEGORY_WORDS.items():
            for w in words:
                if re.search(rf"\b{re.escape(w)}\b", t) and len(w) > size:
                    best, size = cat, len(w)
        return best

    def line(self, b):
        first = b.description.split(".")[0].strip()
        rating = f", rated {b.avgRating:.1f}/5" if b.ratingCount else ""
        return f"- {b.title} by {b.author} ({b.category}, ${b.price:.2f}{rating}). {first}." if first else \
            f"- {b.title} by {b.author} ({b.category}, ${b.price:.2f}{rating})."

    def answer(self, user, text):
        t = norm(text)
        if not t:
            return None
        books = self.catalog.loadBooks()
        if not books:
            return None
        book = self.findBook(t, books)
        if WROTE.search(t) and book:
            return f"{book.title} was written by {book.author} and published in {book.year}."
        if CHEAP.search(t) or PRICEY.search(t):
            pick = min(books, key=lambda b: (b.price, b.title)) if CHEAP.search(t) else \
                max(books, key=lambda b: (b.price, b.title))
            word = "cheapest" if CHEAP.search(t) else "most expensive"
            return f"The {word} book we carry is {pick.title} by {pick.author} at ${pick.price:.2f}."
        if BEST.search(t):
            rated = [b for b in books if b.ratingCount]
            if not rated:
                return "No book has been rated yet."
            pick = max(rated, key=lambda b: (b.avgRating, b.ratingCount, b.title))
            return f"The best rated book is {pick.title} by {pick.author}, {pick.avgRating:.1f}/5 from {pick.ratingCount} rating(s)."
        if COUNT.search(t):
            return f"We carry {len(books)} books."
        if CATS.search(t) and re.search(r"\b(what|which|list|show|have|carry|do you)\b", t):
            counts = {}
            for b in books:
                counts[b.category] = counts.get(b.category, 0) + 1
            return "We carry these categories: " + ", ".join(f"{c} ({n})" for c, n in sorted(counts.items())) + "."
        if not book:
            authored = self.findAuthor(t, books)
            if authored and BY.search(t):
                name = authored[0].author
                titles = sorted({b.title for b in authored})
                return f"Books by {name} in our catalog: " + ", ".join(titles) + "."
        cat = self.category(t)
        if cat and not book and ASKING.search(t):
            skip = self.owned(user)
            picks = [b for b in self.catalog.booksInCategories([cat]) if b.bookId not in skip and b.listStatus != "NO_ORDER"]
            if not picks:
                return f"You already own every {cat} book we carry."
            return f"Top {cat} picks:\n" + "\n".join(self.line(b) for b in picks[:3])
        return None


class ChatReply:
    def __init__(self, text, source):
        self.text = text
        self.source = source


class ChatService:
    def __init__(self, users, catalog, orders, rag, llm, finance, mood):
        self.users = users
        self.catalog = catalog
        self.orders = orders
        self.rag = rag
        self.llm = llm
        self.finance = finance
        self.mood = mood
        self.qa = CatalogQA(catalog, orders)

    def classifyIntent(self, text):
        t = text.lower()
        has = lambda ws: any(w in t for w in ws)
        if has(["revenue", "profit", "finance", "financial", "sales report", "income", "earnings"]):
            return "finance"
        if has(["no-order", "to-order", "order list", "no order list", "to order list"]):
            return "booklists"
        if has(["i saved", "my savings", "how much have i saved", "vip savings", "discount i got"]):
            return "savings"
        if has(["my balance", "my orders", "my account", "my warnings", "my purchases", "my status"]):
            return "account"
        if has(["i feel", "i'm feeling", "im feeling", "mood", "stressed", "bored", "sad ", "recommend me", "suggest a book",
                "something to read", "i want something"]):
            return "mood"
        return "general"

    def permits(self, level, intent):
        return level >= REQUIRED_LEVEL.get(intent, 1)

    def scopeTerms(self):
        terms = set(SCOPE_WORDS)
        for b in self.catalog.loadBooks():
            for field in (b.title, b.author, b.category):
                terms.update(w for w in re.findall(r"[a-z]+", field.lower()) if len(w) > 3)
        return terms

    def isGreeting(self, text):
        words = re.findall(r"[a-z]+", text.lower())
        return bool(words) and len(words) <= 4 and words[0] in GREETINGS

    def inScope(self, text):
        words = set(re.findall(r"[a-z]+", text.lower()))
        words |= {w[:-1] for w in words if w.endswith("s")}
        return bool(words & self.scopeTerms())

    def catalogPrompt(self, text):
        lines = [f"- {b.title} by {b.author} ({b.category})" for b in self.catalog.loadBooks()]
        return ("You are the assistant of a small online bookstore. The store sells ONLY these books:\n" +
                "\n".join(lines) +
                "\nRules: talk only about these books and how the store works. Never recommend or describe a book that is "
                "not in the list; if asked about one, say the store does not carry it. If the question is not about books "
                "or this store, reply exactly: " + OFF_TOPIC + "\nKeep the answer short.\nQuestion: " + text)

    def routeToRagOrLlm(self, text):
        isLocal, passages = self.rag.isLocalQuestion(text)
        if not isLocal and NO_MONEY.search(text):
            isLocal, passages = self.rag.isLocalQuestion(NO_MONEY_QUERY)
        if isLocal:
            ans = self.rag.answerFromPassages(text, passages, self.llm)
            return ans + "\n[Powered by Smart Bookstore RAG]", "RAG"
        if AVAILABILITY.search(text):
            return NOT_CARRIED, "RULE"
        if not self.inScope(text):
            return OFF_TOPIC, "RULE"
        if not self.llm.isOnline():
            return "The language model is offline right now, and the local store files have no answer for that.", "RULE"
        return self.llm.ask(self.catalogPrompt(text)) + "\n[answered by the LLM]", "LLM"

    def accountAnswer(self, user):
        if user.type == SU:
            return "You are signed in as the super user. The super user has no shopping account or balance."
        u = self.users.getUser(user.userId)
        return (f"Balance: ${u.balance():.2f}. Purchases: {u.purchaseCount}. Total spent: ${u.totalSpent:.2f}. "
                f"Warnings: {u.warningCount}. Status: {u.status}. Type: {u.type}.")

    def savingsAnswer(self, user):
        if user.type == SU:
            return "The super user has no shopping account. Ask for the revenue report to see the VIP discounts given."
        total = 0.0
        for o in FileStore.readLines(ORDERS):
            if o[1] == str(user.userId) and o[6] == PAID:
                total += float(o[4])
        return f"Your VIP discounts have saved you ${total:.2f} so far."

    def listsAnswer(self):
        no, to = self.catalog.lists()
        return ("No-order list: " + (", ".join(b.title for b in no) or "none") + "\n" +
                "To-order list: " + (", ".join(b.title for b in to) or "none"))

    def handleQuery(self, user, text):
        text = str(text).strip()
        if not text:
            return ChatReply("", "RULE")
        if self.isGreeting(text):
            return ChatReply(GREETING, "RULE")
        intent = self.classifyIntent(text)
        if not self.permits(user.chatLevel(), intent):
            return ChatReply(DENIED, "RULE")
        if intent == "finance":
            return ChatReply(self.finance.generate(), "RULE")
        if intent == "booklists":
            return ChatReply(self.listsAnswer(), "RULE")
        if intent == "account":
            return ChatReply(self.accountAnswer(user), "RULE")
        if intent == "savings":
            return ChatReply(self.savingsAnswer(user), "RULE")
        if intent == "mood":
            return ChatReply(self.mood.suggest(user, text), "RULE")
        local = self.qa.answer(user, text)
        if local:
            return ChatReply(local + "\n[Powered by Smart Bookstore RAG]", "RAG")
        answer, source = self.routeToRagOrLlm(text)
        return ChatReply(answer, source)
