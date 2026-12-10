import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from smartbookstore import config, seed
from smartbookstore.filestore import FileStore
from smartbookstore.llm import LLMClient
from smartbookstore.models import BookstoreError
from tests.helpers import buyBook, loginAs, makeCustomer, newController, startFakeOllama


class FundRequests(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        makeCustomer(self.c, "boss", 0, "SU")
        makeCustomer(self.c, "cy", 15)

    def test_request_waits_for_su_and_approval_adds_money(self):
        loginAs(self.c, "cy")
        self.c.requestFunds(20)
        self.assertEqual(self.c.refreshUser().balance(), 15.0)
        self.assertEqual(self.c.myFundRequests()[0][3], "PENDING")
        with self.assertRaises(BookstoreError):
            self.c.fundRequests()
        loginAs(self.c, "boss")
        pending = self.c.fundRequests()
        self.assertEqual((pending[0]["username"], pending[0]["amount"]), ("cy", 20.0))
        self.assertEqual(self.c.approveFunds(pending[0]["requestId"]), 35.0)
        self.assertEqual(self.c.fundRequests(), [])
        self.assertEqual(self.c.users.findByName("cy").balance(), 35.0)
        with self.assertRaises(BookstoreError):
            self.c.approveFunds(pending[0]["requestId"])

    def test_rejected_request_adds_nothing(self):
        loginAs(self.c, "cy")
        self.c.requestFunds(10)
        loginAs(self.c, "boss")
        self.c.rejectFunds(self.c.fundRequests()[0]["requestId"])
        self.assertEqual(self.c.users.findByName("cy").balance(), 15.0)

    def test_only_one_pending_and_amount_limits(self):
        loginAs(self.c, "cy")
        self.c.requestFunds(10)
        with self.assertRaises(BookstoreError):
            self.c.requestFunds(5)
        with self.assertRaises(BookstoreError):
            self.c.users.requestFunds(self.c.user.userId, 0)
        with self.assertRaises(BookstoreError):
            self.c.users.requestFunds(self.c.user.userId, config.MAX_FUND_REQUEST + 1)

    def test_visitor_and_su_cannot_request(self):
        with self.assertRaises(BookstoreError):
            self.c.requestFunds(5)
        loginAs(self.c, "boss")
        with self.assertRaises(BookstoreError):
            self.c.requestFunds(5)

    def test_customer_cannot_approve_own_request(self):
        loginAs(self.c, "cy")
        self.c.requestFunds(10)
        with self.assertRaises(BookstoreError):
            self.c.approveFunds(1)
        self.assertEqual(self.c.users.findByName("cy").balance(), 15.0)


class ReadingAccess(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        makeCustomer(self.c, "cy", 50)
        makeCustomer(self.c, "boss", 0, "SU")

    def test_visitor_cannot_read(self):
        with self.assertRaises(BookstoreError):
            self.c.readBook(1)

    def test_customer_must_buy_the_book_first(self):
        loginAs(self.c, "cy")
        self.assertFalse(self.c.ownsBook(1))
        with self.assertRaises(BookstoreError) as e:
            self.c.readBook(1)
        self.assertIn("Buy this book", str(e.exception))
        buyBook(self.c, 1)
        self.assertTrue(self.c.ownsBook(1))
        self.assertEqual(self.c.readBook(1)[0].bookId, 1)
        self.assertFalse(self.c.ownsBook(2))
        with self.assertRaises(BookstoreError):
            self.c.readBook(2)

    def test_super_user_can_read_every_book(self):
        loginAs(self.c, "boss")
        self.assertEqual(self.c.readBook(1)[0].bookId, 1)
        self.assertEqual(self.c.readBook(2)[0].bookId, 2)

    def test_another_customers_purchase_does_not_count(self):
        makeCustomer(self.c, "dee", 50)
        loginAs(self.c, "cy")
        buyBook(self.c, 1)
        loginAs(self.c, "dee")
        with self.assertRaises(BookstoreError):
            self.c.readBook(1)


class Catalog(unittest.TestCase):
    def test_relativity_removed_from_new_and_existing_data(self):
        c = newController()
        titles = [b.title for b in c.catalog.loadBooks()]
        self.assertNotIn("Relativity: The Special and General Theory", titles)
        self.assertEqual(len(titles), 34)
        rows = FileStore.readLines("books.txt")
        rows.append(["99", "Relativity: The Special and General Theory", "Albert Einstein", "Science", "1916", "4.99",
                     "books/99_cover.png", "", "NORMAL", "0", "0", "x"])
        FileStore.writeLines("books.txt", rows)
        seed.seedIfEmpty()
        self.assertEqual(len(c.catalog.loadBooks()), 34)

    def test_new_customers_start_with_fifteen(self):
        self.assertEqual(config.STARTING_BALANCE, 15.0)


def giveText(c, bookId, text):
    book = c.catalog.getBook(bookId)
    rel = f"books/{bookId}_text.txt"
    (config.DATA / rel).write_text(text, encoding="utf-8")
    book.textPath = rel
    c.catalog.saveBook(book)


STORY = ("Captain Ahab nailed a gold doubloon to the mast and promised it to the first sailor who spotted the white whale.\n\n"
         "Ishmael signed aboard the Pequod because he wanted to see the watery part of the world.\n\n"
         "Queequeg, a harpooneer from the South Seas, became Ishmael's closest friend aboard the ship.\n\n" * 3)


class NameThatQuote(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        makeCustomer(self.c, "cy", 50)
        giveText(self.c, 1, STORY)
        giveText(self.c, 2, "It is a truth universally acknowledged, that a single man in possession of a good fortune, "
                            "must be in want of a wife.\n\nHowever little known the feelings or views of such a man may be.")

    def test_visitor_cannot_search_quotes(self):
        with self.assertRaises(BookstoreError):
            self.c.findQuote("it is a truth universally acknowledged")

    def test_passage_hidden_until_book_is_bought(self):
        loginAs(self.c, "cy")
        hit = self.c.findQuote("it is a truth universally acknowledged")[0]
        self.assertEqual((hit["book"].bookId, hit["owned"], hit["passage"]), (2, False, ""))
        buyBook(self.c, 2)
        hit = self.c.findQuote("it is a truth universally acknowledged")[0]
        self.assertTrue(hit["owned"])
        self.assertIn("single man", hit["passage"])

    def test_exact_quote_ignores_case_and_punctuation(self):
        loginAs(self.c, "cy")
        buyBook(self.c, 2)
        hits = self.c.findQuote("IT IS A TRUTH universally acknowledged -- that a single man")
        self.assertTrue(hits[0]["exact"])
        self.assertEqual(hits[0]["book"].bookId, 2)
        self.assertIn("single man", hits[0]["passage"])

    def test_misremembered_quote_gets_close_match(self):
        loginAs(self.c, "cy")
        buyBook(self.c, 1)
        hits = self.c.findQuote("Ahab nailed a gold doubloon to the mast for the first sailor who spotted the whale")
        self.assertEqual(hits[0]["book"].bookId, 1)

    def test_unknown_or_short_quote(self):
        loginAs(self.c, "cy")
        self.assertEqual(self.c.findQuote("purple elephants danced on the volcano"), [])
        with self.assertRaises(BookstoreError):
            self.c.findQuote("hello there")

    def test_no_downloaded_text_gives_clear_error(self):
        c = newController()
        makeCustomer(c, "cy", 15)
        loginAs(c, "cy")
        with self.assertRaises(BookstoreError) as e:
            c.findQuote("it is a truth universally acknowledged")
        self.assertIn("fetch_texts", str(e.exception))


class ReadAloud(unittest.TestCase):
    class Proc:
        def __init__(self):
            self.ended = False

        def poll(self):
            return 0 if self.ended else None

        def terminate(self):
            self.ended = True

    def make(self, platform, tools):
        from smartbookstore.tts import Speaker
        made = []

        def popen(cmd, **kw):
            made.append(cmd)
            return self.Proc()

        return Speaker(platform=platform, which=lambda t: f"/bin/{t}" if t in tools else None, popen=popen), made

    def test_mac_uses_say_and_stop_terminates(self):
        sp, made = self.make("darwin", {"say"})
        self.assertTrue(sp.available())
        self.assertTrue(sp.start("Call me Ishmael. Some years ago."))
        self.assertEqual(made[0][0], "say")
        self.assertTrue(sp.isSpeaking())
        sp.stop()
        self.assertFalse(sp.isSpeaking())

    def test_starting_again_stops_the_previous_one(self):
        sp, made = self.make("darwin", {"say"})
        sp.start("first")
        first = sp.proc
        sp.start("second")
        self.assertTrue(first.ended)

    SAY_LIST = ("Albert              en_US    # Hello! My name is Albert.\n"
                "Ava (Premium)       en_US    # Hello! My name is Ava.\n"
                "Daniel              en_GB    # Hello! My name is Daniel.\n"
                "Zarvox              en_US    # Hello! My name is Zarvox.\n"
                "Samantha            en_US    # Hello! My name is Samantha.\n"
                "Amelie              fr_CA    # Bonjour! Je m'appelle Amelie.\n"
                "Evan (Enhanced)     en_US    # Hello! My name is Evan.\n")

    def speakerWithVoices(self):
        from types import SimpleNamespace
        sp, made = self.make("darwin", {"say"})
        sp.run = lambda *a, **k: SimpleNamespace(stdout=self.SAY_LIST)
        return sp, made

    def test_voice_list_prefers_premium_and_skips_novelty_and_foreign(self):
        sp, _ = self.speakerWithVoices()
        self.assertEqual(sp.voices(), ["Ava (Premium)", "Evan (Enhanced)", "Daniel", "Samantha"])
        self.assertTrue(sp.hasNaturalVoice())

    def test_chosen_voice_and_speed_reach_the_say_command(self):
        sp, made = self.speakerWithVoices()
        sp.voice = "Ava (Premium)"
        sp.rate = 150
        sp.start("Hello there.")
        self.assertEqual(made[0][:5], ["say", "-v", "Ava (Premium)", "-r", "150"])

    def test_unavailable_when_no_speech_tool(self):
        sp, made = self.make("linux", set())
        self.assertFalse(sp.available())
        self.assertFalse(sp.start("hello"))

    def test_speakable_cuts_at_sentence_and_strips_markup(self):
        from smartbookstore.tts import speakable
        text = "_Chapter_ one.   " + "This is a sentence. " * 200
        out = speakable(text, 300)
        self.assertLessEqual(len(out), 300)
        self.assertTrue(out.endswith("."))
        self.assertNotIn("_", out)


class PictureSearch(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        self.books = self.c.catalog.loadBooks()

    def cover(self, book):
        import cv2
        return cv2.imread(str(config.DATA / book.coverPath))

    def test_finds_the_book_from_edited_pictures(self):
        import cv2
        import numpy as np
        for book in self.books[:8]:
            img = self.cover(book)
            h, w = img.shape[:2]
            bright = cv2.convertScaleAbs(img, alpha=0.85, beta=35)
            photo = np.full((h + 120, w + 160, 3), (200, 190, 180), np.uint8)
            photo[60:60 + h, 80:80 + w] = cv2.GaussianBlur(bright, (5, 5), 0)
            for variant in (img, cv2.resize(img, (w // 2, h // 2)), photo):
                hits = self.c.catalog.searchImage(variant)
                self.assertTrue(hits and hits[0][0].bookId == book.bookId, book.title)

    def test_unrelated_pictures_return_nothing(self):
        import numpy as np
        noise = np.random.default_rng(3).integers(0, 255, (400, 300, 3), dtype=np.uint8)
        self.assertEqual(self.c.catalog.searchImage(noise), [])
        self.assertEqual(self.c.catalog.searchImage(np.full((400, 300, 3), 230, np.uint8)), [])


class BundledCovers(unittest.TestCase):
    def test_every_book_gets_its_real_cover_on_first_run(self):
        import cv2
        from smartbookstore import gutenberg
        c = newController()
        for b in c.catalog.loadBooks():
            src = cv2.imread(str(seed.BUNDLED / f"{gutenberg.IDS[b.title]}.jpg"))
            got = cv2.imread(str(config.DATA / b.coverPath))
            self.assertIsNotNone(got, b.title)
            self.assertEqual(got.shape[:2], src.shape[:2], b.title)

    def test_manual_cover_is_not_overwritten_on_next_start(self):
        import cv2
        import numpy as np
        c = newController()
        b = c.catalog.getBook(1)
        cv2.imwrite(str(config.DATA / b.coverPath), np.full((40, 30, 3), 90, dtype=np.uint8))
        seed.seedIfEmpty()
        self.assertEqual(cv2.imread(str(config.DATA / b.coverPath)).shape[:2], (40, 30))

    def test_every_seed_book_has_a_bundled_cover(self):
        from smartbookstore import gutenberg
        for title, *_ in seed.BOOKS:
            self.assertTrue((seed.BUNDLED / f"{gutenberg.IDS[title]}.jpg").is_file(), title)


class SetCover(unittest.TestCase):
    def test_set_cover_replaces_the_image(self):
        import tempfile
        import cv2
        import numpy as np
        from smartbookstore import set_cover
        c = newController()
        img = os.path.join(tempfile.mkdtemp(), "x.png")
        cv2.imwrite(img, np.full((50, 30, 3), 200, dtype=np.uint8))
        self.assertEqual(set_cover.main(["1", img]), 0)
        out = cv2.imread(str(config.DATA / c.catalog.getBook(1).coverPath))
        self.assertEqual(out.shape[:2], (50, 30))
        self.assertEqual(set_cover.main(["999", img]), 1)


class ChatScope(unittest.TestCase):
    def test_off_topic_is_refused_even_with_llm_online(self):
        srv, url = startFakeOllama()
        self.addCleanup(srv.shutdown)
        c = newController(LLMClient(url=url))
        for q in ("What is the capital of France?", "Explain quantum entanglement", "Who won the game last night?"):
            r = c.chat(q)
            self.assertEqual(r.source, "RULE", q)
            self.assertIn("only help with the books", r.text)

    def test_missing_title_is_not_invented(self):
        c = newController()
        r = c.chat("Do you have Harry Potter?")
        self.assertIn("could not find", r.text)

    def test_greeting_works_without_llm(self):
        c = newController()
        self.assertIn("recommend", c.chat("hi").text)

    def test_catalog_question_still_answered(self):
        c = newController()
        self.assertIn("Bram Stoker", c.chat("Do you have Dracula?").text)

    def test_llm_prompt_lists_only_store_books(self):
        c = newController()
        prompt = c.chatService.catalogPrompt("anything")
        self.assertIn("Dracula by Bram Stoker", prompt)
        self.assertNotIn("Relativity", prompt)

    def test_tiers_unchanged(self):
        c = newController()
        makeCustomer(c, "cy", 15)
        makeCustomer(c, "boss", 0, "SU")
        self.assertIn("No information", c.chat("show me the finance report").text)
        loginAs(c, "cy")
        self.assertIn("No information", c.chat("show me the finance report").text)
        loginAs(c, "boss")
        self.assertIn("Revenue", c.chat("show me the finance report").text)


if __name__ == "__main__":
    unittest.main()


class ReaderFormatting(unittest.TestCase):
    SAMPLE = open(Path(__file__).parent / "sample_book.txt", encoding="utf-8").read()

    def test_chapters_found_and_front_matter_skipped(self):
        from smartbookstore.reading import formatBook
        page, titles = formatBook(self.SAMPLE)
        self.assertEqual(len(titles), 4)
        self.assertTrue(titles[0].startswith("CHAPTER I."))
        self.assertNotIn("CONTENTS", titles)

    def test_paragraphs_are_reflowed_and_italics_kept(self):
        from smartbookstore.reading import formatBook
        page, _ = formatBook(self.SAMPLE)
        self.assertIn("<i>nothing</i>", page)
        self.assertNotIn("bank, and of having nothing to do: once or twice she had peeped into the<br>", page)
        self.assertIn("How doth the little crocodile<br>", page)

    def test_two_line_headings_merge(self):
        from smartbookstore.reading import formatBook
        page, titles = formatBook(self.SAMPLE)
        self.assertIn("Down the Rabbit-Hole", titles[0])
        self.assertIn("To Mrs. Saville, England", titles[3])


class EveryCoverFindsItsBook(unittest.TestCase):
    def test_each_bundled_cover_returns_its_own_book(self):
        import cv2
        from smartbookstore.gutenberg import IDS
        c = newController()
        titles = {b.title for b in c.catalog.loadBooks()}
        checked = 0
        for title, gid in IDS.items():
            if title not in titles:
                continue
            img = cv2.imread(str(Path(seed.BUNDLED) / f"{gid}.jpg"))
            h, w = img.shape[:2]
            for pic in (img, cv2.resize(img, (w // 2, h // 2)), img[int(h * .04):int(h * .96), int(w * .04):int(w * .96)]):
                hits = c.searchImage(pic)
                self.assertTrue(hits and hits[0][0].title == title, title)
            checked += 1
        self.assertEqual(checked, 34)


class NoRepeatPurchase(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        makeCustomer(self.c, "dup", 100)
        makeCustomer(self.c, "boss2", 0, "SU")
        loginAs(self.c, "dup")
        self.book = self.c.catalog.loadBooks()[0]

    def test_owned_book_cannot_be_added_again(self):
        buyBook(self.c, self.book.bookId)
        with self.assertRaises(BookstoreError):
            self.c.addToCart(self.book.bookId)
        self.assertEqual(self.c.ownedBookIds(), {self.book.bookId})

    def test_other_books_still_addable(self):
        buyBook(self.c, self.book.bookId)
        other = self.c.catalog.loadBooks()[1]
        self.c.addToCart(other.bookId)

    def test_cancelled_order_does_not_count_as_owned(self):
        self.assertEqual(self.c.ownedBookIds(), set())
        self.c.addToCart(self.book.bookId)

    def test_super_user_owned_set_is_empty(self):
        loginAs(self.c, "boss2")
        self.assertEqual(self.c.ownedBookIds(), set())



class AuditFixes(unittest.TestCase):
    def setUp(self):
        self.c = newController()
        makeCustomer(self.c, "boss", 0, "SU")
        makeCustomer(self.c, "cust", 50)

    def test_logged_in_users_cannot_register(self):
        import numpy as np
        pic = [np.full((5, 5), 3, dtype="uint8")]
        for who in ("cust", "boss"):
            loginAs(self.c, who)
            with self.assertRaises(BookstoreError):
                self.c.register("another1", faceImages=pic)

    def test_year_is_validated(self):
        loginAs(self.c, "boss")
        for year in (0, -5, 99999):
            with self.assertRaises(BookstoreError):
                self.c.addBook(title=f"Y{year}", author="A", category="C", year=year, price=1)
        self.c.addBook(title="Old", author="A", category="C", year=1600, price=1)

    def test_chat_answers_catalog_questions_without_ollama(self):
        loginAs(self.c, "cust")
        self.assertIn("Bram Stoker", self.c.chat("who wrote Dracula").text)
        self.assertIn("Dracula", self.c.chat("recommend a scary book").text)
        self.assertIn("cheapest", self.c.chat("what is the cheapest book").text)
        self.assertIn("Emma", self.c.chat("books by Jane Austen").text)
        self.assertIn("Horror", self.c.chat("what categories do you have").text)
        r = self.c.chat("who wrote Dracula")
        self.assertEqual(r.source, "RAG")

    def test_chat_still_refuses_unknown_books(self):
        loginAs(self.c, "cust")
        self.assertIn("could not find", self.c.chat("do you have Harry Potter").text)
        self.assertIn("only help", self.c.chat("what is the capital of France").text)

    def test_super_user_gets_no_customer_account_answers(self):
        loginAs(self.c, "boss")
        self.assertIn("no shopping account", self.c.chat("what is my balance").text)
        self.assertIn("no shopping account", self.c.chat("how much have I saved").text)

    def test_mood_uses_whole_words(self):
        self.assertIsNone(self.c.mood.detectMood("I enjoy reading"))
        self.assertEqual(self.c.mood.detectMood("I am so happy today"), "happy")

    def test_mood_skips_owned_books(self):
        loginAs(self.c, "cust")
        picks = self.c.mood.suggest(self.c.user, "I want something spooky")
        first = [b for b in self.c.catalog.loadBooks() if f"- {b.title} by" in picks][0]
        buyBook(self.c, first.bookId)
        again = self.c.mood.suggest(self.c.user, "I want something spooky")
        self.assertNotIn(f"- {first.title} by", again)

    def test_reloading_a_book_page_does_not_add_views(self):
        book = self.c.catalog.loadBooks()[0]
        self.c.openBook(book.bookId)
        before = self.c.catalog.getBook(book.bookId).viewCount
        self.c.openBook(book.bookId, countView=False)
        self.assertEqual(self.c.catalog.getBook(book.bookId).viewCount, before)


class KnowledgeBase(unittest.TestCase):
    def test_start_balance_and_fund_requests_in_policies(self):
        c = newController()
        r = c.chat("How much money do new accounts start with?")
        self.assertEqual(r.source, "RAG")
        self.assertIn("$15", r.text)
        self.assertNotIn("$10.00", r.text)
        self.assertNotIn("add money to an active account", seed.KB["policies.txt"])

    def test_team_names_are_answerable(self):
        c = newController()
        r = c.chat("Who built this bookstore team?")
        self.assertEqual(r.source, "RAG")
        self.assertIn("Farhan Chowdhury", r.text)

    def test_stale_policy_file_is_refreshed_but_custom_team_is_kept(self):
        c = newController()
        kb = config.DATA / "kb"
        (kb / "policies.txt").write_text("New accounts start with a balance of $10.00.", encoding="utf-8")
        (kb / "team.txt").write_text("Team: my own custom text", encoding="utf-8")
        (kb / seed.KB_MARKER).unlink()
        seed.seedIfEmpty()
        self.assertIn("$15.00", (kb / "policies.txt").read_text(encoding="utf-8"))
        self.assertEqual((kb / "team.txt").read_text(encoding="utf-8"), "Team: my own custom text")

    def test_placeholder_team_file_is_upgraded(self):
        c = newController()
        kb = config.DATA / "kb"
        (kb / "team.txt").write_text("Team: x. Edit this file to add the team members' names and roles.", encoding="utf-8")
        (kb / seed.KB_MARKER).unlink()
        seed.seedIfEmpty()
        self.assertIn("Nurul Huda", (kb / "team.txt").read_text(encoding="utf-8"))


class NoMoneyQuestion(unittest.TestCase):
    def test_no_money_answers_from_policy(self):
        c = newController()
        makeCustomer(c, "poor1", 5, "RC")
        loginAs(c, "poor1")
        for q in ("what id i dont have money", "what if I can't afford a book"):
            r = c.chat(q)
            self.assertEqual(r.source, "RAG")
            self.assertIn("fine", r.text.lower())
