import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from smartbookstore import config, fetch_texts, gui, seed
from smartbookstore.catalog import BookCatalog

app = QApplication.instance() or QApplication([])


class ReaderTests(unittest.TestCase):
    def setUp(self):
        config.set_data_dir(tempfile.mkdtemp(prefix="bstext_"))
        seed.seedIfEmpty()
        self.catalog = BookCatalog()
        self.book = self.catalog.loadBooks()[0]

    def test_clean_strips_gutenberg_header_and_footer(self):
        raw = (b"license text\n*** START OF THE PROJECT GUTENBERG EBOOK X ***\nChapter 1\nIt began.\n"
               b"*** END OF THE PROJECT GUTENBERG EBOOK X ***\nmore license")
        self.assertEqual(fetch_texts.clean(raw), "Chapter 1\nIt began.")

    def test_title_check_rejects_wrong_book(self):
        right = b"Title: Pride and Prejudice\nAuthor: Jane Austen"
        wrong = b"Title: Moby Dick\nAuthor: Herman Melville"
        self.assertTrue(fetch_texts.matches(right, "Pride and Prejudice"))
        self.assertFalse(fetch_texts.matches(wrong, "Pride and Prejudice"))

    def test_every_seed_book_has_an_id(self):
        missing = [b.title for b in self.catalog.loadBooks() if b.title not in fetch_texts.IDS]
        self.assertEqual(missing, [])

    def test_reader_shows_description_when_no_text(self):
        self.assertEqual(self.catalog.readText(self.book), "")
        dlg = gui.ReaderDialog(None, self.book, "")
        self.assertIn(self.book.description, dlg.view.toPlainText())
        self.assertIn("fetch_texts", dlg.view.toPlainText())

    def test_reader_shows_saved_text(self):
        rel = f"books/{self.book.bookId}_text.txt"
        (config.DATA / rel).write_text("Call me Ishmael.", encoding="utf-8")
        self.book.textPath = rel
        self.catalog.saveBook(self.book)
        book = self.catalog.getBook(self.book.bookId)
        self.assertEqual(self.catalog.readText(book), "Call me Ishmael.")
        dlg = gui.ReaderDialog(None, book, self.catalog.readText(book))
        self.assertEqual(dlg.view.toPlainText(), "Call me Ishmael.")


if __name__ == "__main__":
    unittest.main()
