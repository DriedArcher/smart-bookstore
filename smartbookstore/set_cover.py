import sys
import cv2
from . import config, seed
from .catalog import BookCatalog


def main(argv):
    if len(argv) != 2 or not argv[0].isdigit():
        print("Usage: python -m smartbookstore.set_cover <book id> <image file>")
        return 1
    seed.seedIfEmpty()
    book = BookCatalog().getBook(int(argv[0]))
    if book is None:
        print("No book with that id.")
        return 1
    img = cv2.imread(argv[1])
    if img is None:
        print("Could not read that image.")
        return 1
    h, w = img.shape[:2]
    if h > 600:
        img = cv2.resize(img, (int(w * 600 / h), 600), interpolation=cv2.INTER_AREA)
    dest = config.DATA / book.coverPath
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), img)
    print(f"Cover set for {book.title}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
