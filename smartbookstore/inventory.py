from .filestore import FileStore
from .models import BookstoreError

STOCK = "stock.txt"
DEFAULT_STOCK = 20

class InventoryManager:#for managing stock of books in the bookstore
    def getStock(self, bookId):
        for row in FileStore.readLines(STOCK):
            if row[0] == str(bookId):
                return int(row[1])
        FileStore.appendLine(STOCK, [bookId, DEFAULT_STOCK])
        return DEFAULT_STOCK
    #sets the stock of a book to a specific number of copies
    def setStock(self, bookId, copies):
        copies = int(copies)
        if copies < 0:
            raise BookstoreError("Stock cannot be negative.")
        if not FileStore.replaceLine(STOCK, bookId, [bookId, copies]):
            FileStore.appendLine(STOCK, [bookId, copies])

    def checkAvailability(self, book, quantity):
        if quantity < 1:
            raise BookstoreError("Quantity must be above 0.")
        left = self.getStock(book.bookId)
        if quantity > left:
            if left == 0:
                raise BookstoreError(f"'{book.title}' is out of stock.")
            raise BookstoreError(f"Only {left} copies of '{book.title}' are left.")
#verifies that all items in the cart are available in stock
    def verifyCart(self, cart):
        for book, quantity in cart.items.values():
            self.checkAvailability(book, quantity)
#reduces the stock of each book in the cart by the quantity purchased
    def reduceStock(self, cart):
        for book, quantity in cart.items.values():
            self.setStock(book.bookId, self.getStock(book.bookId) - quantity)