import os
import sys
import unittest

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
