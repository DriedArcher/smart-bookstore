import html
import sys
import traceback
import cv2
from PySide6.QtCore import QPoint, QSettings, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPalette, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QScrollArea, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTextBrowser, QTextEdit, QVBoxLayout, QWidget)
from .models import BookstoreError
from .chat import GREETING
from .reading import formatBook
from .tts import RATES, Speaker, rankVoice

SYNC = False
_ACTIVE = []

STYLE = """
QWidget { font-size: 14px; color: #1b1b1b; }
QMainWindow, QStackedWidget > QWidget { background: #faf8f4; }
QFrame#card { background: white; border: 1px solid #e4dfd5; border-radius: 12px; }
QPushButton { background: #1c5d4f; color: white; border: none; border-radius: 8px; padding: 9px 16px; font-weight: 600; }
QPushButton:hover { background: #247a67; }
QPushButton:disabled { background: #b5bfba; }
QPushButton[flat="true"] { background: #efeae0; color: #1b1b1b; }
QLineEdit, QTextEdit, QComboBox, QDoubleSpinBox, QTableWidget, QTextBrowser, QListWidget {
    background: white; border: 1px solid #d9d3c7; border-radius: 6px; padding: 4px; }
QHeaderView::section { background: #efeae0; border: none; padding: 6px; font-weight: 700; }
QLabel#h1 { font-size: 22px; font-weight: 800; }
QLabel#h2 { font-size: 16px; font-weight: 700; }
QLabel#muted { color: #6b6b6b; }
QLabel#bad { color: #b3261e; font-weight: 600; }
QLabel#good { color: #1b7a3a; font-weight: 600; }
QLabel#promo { background: #1c5d4f; color: white; padding: 7px; font-weight: 600; }
QFrame#nav { background: white; border-bottom: 1px solid #e4dfd5; }
QFrame#nav QLabel { color: #1b1b1b; background: transparent; }
QLabel#brand { font-size: 21px; font-weight: 800; color: #1c5d4f; padding-right: 18px; }
QFrame#nav QPushButton { background: transparent; color: #1b1b1b; border: none; border-bottom: 3px solid transparent; border-radius: 0; padding: 12px 14px; font-weight: 600; }
QFrame#nav QPushButton:hover { color: #1c5d4f; background: #f4f1ea; }
QFrame#nav QPushButton:checked { color: #1c5d4f; border-bottom: 3px solid #1c5d4f; background: transparent; }
QFrame#hero { background: #1c5d4f; border-radius: 14px; }
QFrame#hero QLabel { color: white; background: transparent; }
QLabel#heroTitle { font-size: 30px; font-weight: 800; }
QFrame#hero QLineEdit { background: white; color: #1b1b1b; border: none; border-radius: 8px; padding: 10px; }
QFrame#hero QPushButton { background: #f2b84b; color: #1b1b1b; }
QFrame#hero QPushButton:hover { background: #f6c76d; }
QFrame#brandPanel { background: #1c5d4f; border-top-left-radius: 14px; border-bottom-left-radius: 14px; border: none; }
QFrame#brandPanel QLabel { color: white; background: transparent; font-size: 14px; }
QFrame#brandPanel QLabel#brandBig { font-size: 30px; font-weight: 800; }
QPushButton#link { background: transparent; color: #1c5d4f; padding: 4px 0; font-weight: 700; }
QPushButton#link:hover { background: transparent; color: #247a67; text-decoration: underline; }
QLabel#banner { background: #fff4d6; border: 1px solid #e3c36a; border-radius: 6px; padding: 8px; }
QFrame#card QLabel { background: transparent; }
QFrame#tile { background: white; border: 1px solid #ece7dc; border-radius: 10px; }
QFrame#tile:hover { border: 1px solid #1c5d4f; }
QFrame#tile QLabel { background: transparent; }
QLabel#tileTitle { font-size: 14px; font-weight: 700; color: #1b1b1b; }
QLabel#tileAuthor { color: #6b6b6b; font-size: 12px; }
QLabel#tilePrice { font-size: 15px; font-weight: 700; color: #1c5d4f; }
QScrollArea { border: none; background: transparent; }
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border: 1px solid #1c5d4f; }
QTableWidget::item { padding: 4px; }
QTableWidget { gridline-color: #ece7dc; alternate-background-color: #fbf9f5; selection-background-color: #dcebe6; selection-color: #1b1b1b; }
QListWidget::item:selected, QTextBrowser { selection-background-color: #dcebe6; selection-color: #1b1b1b; }
QComboBox QAbstractItemView { background: white; color: #1b1b1b; selection-background-color: #dcebe6; selection-color: #1b1b1b; border: 1px solid #d9d3c7; }
QTabWidget::pane { border: 1px solid #e4dfd5; border-radius: 6px; background: white; top: -1px; }
QTabBar::tab { background: #efeae0; color: #1b1b1b; padding: 8px 16px; border: 1px solid #e4dfd5; border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px; }
QTabBar::tab:selected { background: white; color: #1c5d4f; font-weight: 700; }
QDialog, QMessageBox { background: #ffffff; }
QMessageBox QLabel { color: #1b1b1b; background: transparent; font-size: 14px; min-width: 360px; }
QMessageBox QPushButton, QDialogButtonBox QPushButton { min-width: 88px; }
QToolTip { background: #1c5d4f; color: #ffffff; border: 1px solid #1c5d4f; padding: 5px; }
QScrollBar:vertical { background: #f1ede4; width: 12px; margin: 0; }
QScrollBar::handle:vertical { background: #cfc8b8; border-radius: 6px; min-height: 28px; }
QScrollBar:horizontal { background: #f1ede4; height: 12px; margin: 0; }
QScrollBar::handle:horizontal { background: #cfc8b8; border-radius: 6px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
"""


class Worker(QThread):
    ok = Signal(object)
    bad = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.ok.emit(self.fn())
        except BookstoreError as e:
            self.bad.emit(str(e))
        except Exception as e:
            traceback.print_exc()
            self.bad.emit(f"Unexpected error: {e}")


def runAsync(owner, fn, onOk, onBad=None):
    def fail(msg):
        if onBad:
            onBad(msg)
        else:
            QMessageBox.warning(owner, "Smart Bookstore", msg)

    if SYNC:
        try:
            result = fn()
        except BookstoreError as e:
            fail(str(e))
            return
        onOk(result)
        return
    w = Worker(fn)
    _ACTIVE.append(w)
    QApplication.setOverrideCursor(Qt.WaitCursor)

    def done(r):
        QApplication.restoreOverrideCursor()
        onOk(r)

    def bad(m):
        QApplication.restoreOverrideCursor()
        fail(m)

    w.ok.connect(done)
    w.bad.connect(bad)
    w.finished.connect(lambda: _ACTIVE.remove(w) if w in _ACTIVE else None)
    w.start()


def guard(owner, fn):
    try:
        return fn()
    except BookstoreError as e:
        QMessageBox.warning(owner, "Smart Bookstore", str(e))
    except Exception as e:
        traceback.print_exc()
        QMessageBox.critical(owner, "Smart Bookstore", f"Unexpected error: {e}")
    return None


def money(x):
    return f"${float(x):.2f}"


def stars(n):
    n = int(round(n))
    return "★" * n + "☆" * (5 - n)


def bgrPixmap(img, w, h):
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    hh, ww = rgb.shape[:2]
    qimg = QImage(rgb.data, ww, hh, ww * 3, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qimg).scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def coverPixmap(controller, book, w, h):
    p = controller.catalog.coverFile(book)
    pix = QPixmap(str(p)) if p.exists() else QPixmap()
    if pix.isNull():
        pix = QPixmap(w, h)
        pix.fill(Qt.lightGray)
    return pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def label(text="", name=None, wrap=False):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    return l


def makeTable(headers, stretch=0):
    t = QTableWidget(0, len(headers))
    t.setAlternatingRowColors(True)
    t.setHorizontalHeaderLabels(headers)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.Stretch)
    return t


def fillTable(t, rows, ids=None):
    t.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            item = QTableWidgetItem(str(v))
            if j == 0 and ids is not None:
                item.setData(Qt.UserRole, ids[i])
            t.setItem(i, j, item)


def selectedId(t):
    r = t.currentRow()
    if r < 0:
        return None
    return t.item(r, 0).data(Qt.UserRole)

def selectedIds(t):
    rows = sorted({i.row() for i in t.selectedIndexes()})
    return [t.item(r, 0).data(Qt.UserRole) for r in rows]

def secondary(btn):
    btn.setProperty("flat", True)
    return btn


class CameraWidget(QLabel):
    def __init__(self, detector=None, parent=None):
        super().__init__(parent)
        self.setFixedSize(360, 270)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:#20242e;color:#cfd6e4;border-radius:8px;")
        self.setText("Camera off")
        self.cap = None
        self.frame = None
        self.detector = detector
        self.boxes = []
        self.n = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def start(self):
        if self.cap is not None:
            return True
        try:
            cap = cv2.VideoCapture(0)
            opened = cap.isOpened()
        except Exception:
            opened = False
        if not opened:
            self.setText("No camera found.\nUse 'image file' instead.")
            return False
        self.cap = cap
        self.timer.start(66)
        return True

    def stop(self):
        self.timer.stop()
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.frame = None
        self.setText("Camera off")

    def tick(self):
        if self.cap is None:
            return
        ok, frame = self.cap.read()
        if not ok:
            return
        self.frame = frame
        self.n += 1
        if self.detector is not None and self.n % 4 == 0:
            small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (0, 0), fx=0.5, fy=0.5)
            self.boxes = [(x * 2, y * 2, w * 2, h * 2)
                          for x, y, w, h in self.detector.detectMultiScale(small, 1.1, 5, minSize=(40, 40))]
        view = frame.copy()
        for x, y, w, h in self.boxes:
            cv2.rectangle(view, (x, y), (x + w, y + h), (80, 220, 80), 2)
        self.setPixmap(bgrPixmap(view, self.width(), self.height()))


def readImageFile(path):
    img = cv2.imread(path)
    if img is None:
        raise BookstoreError(f"Could not read image: {path}")
    return img


def readAudioFile(path):
    from .voice import loadWav
    try:
        return loadWav(path)
    except Exception:
        raise BookstoreError("Could not read that audio file. Use a .wav file.")


def recordVoice(seconds=3.0):
    try:
        from .voice import recordClip
        return recordClip(seconds)
    except Exception:
        raise BookstoreError("No microphone available. Use an audio file instead.")


class EnrollDialog(QDialog):
    def __init__(self, win, userType="RC"):
        super().__init__(win)
        self.win = win
        self.c = win.c
        self.userType = userType
        self.faces = []
        self.clips = []
        self.ticks = 0
        self.setWindowTitle("Create super user" if userType == "SU" else "Register")
        self.setMinimumWidth(760)
        root = QVBoxLayout(self)
        root.addWidget(label("Create the super user (store owner)" if userType == "SU" else "Create your account",
                             "h1"))
        root.addWidget(label("Log in later with your face and/or voice. Provide at least one.", "muted"))
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("3-20 letters, digits, dot, dash, underscore")
        form.addRow("Username", self.name)
        root.addLayout(form)
        cols = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(label("Face", "h2"))
        self.cam = CameraWidget(self.c.face.detector)
        left.addWidget(self.cam)
        row = QHBoxLayout()
        self.btnCapture = QPushButton("Capture face (hold still)")
        self.btnCapture.clicked.connect(self.captureFace)
        btnFiles = secondary(QPushButton("Add image files..."))
        btnFiles.clicked.connect(self.addFaceFiles)
        row.addWidget(self.btnCapture)
        row.addWidget(btnFiles)
        left.addLayout(row)
        self.faceLabel = label("0 face images (need 10+ with a clear face)", "muted")
        left.addWidget(self.faceLabel)
        cols.addLayout(left)
        right = QVBoxLayout()
        right.addWidget(label("Voice (optional if you give a face)", "h2"))
        right.addWidget(label("Record 3 short clips. Say a sentence naturally each time.", "muted", True))
        self.btnRecord = QPushButton("Record voice (3 clips x 3 s)")
        self.btnRecord.clicked.connect(self.recordClips)
        btnAudio = secondary(QPushButton("Add audio files (.wav)..."))
        btnAudio.clicked.connect(self.addAudioFiles)
        right.addWidget(self.btnRecord)
        right.addWidget(btnAudio)
        self.voiceLabel = label("0 voice clips", "muted")
        right.addWidget(self.voiceLabel)
        right.addStretch()
        cols.addLayout(right)
        root.addLayout(cols)
        self.status = label("", "muted", True)
        root.addWidget(self.status)
        bottom = QHBoxLayout()
        bottom.addStretch()
        self.btnCancel = secondary(QPushButton("Cancel"))
        self.btnCancel.clicked.connect(self.reject)
        self.btnRegister = QPushButton("Create account")
        self.btnRegister.clicked.connect(self.submit)
        bottom.addWidget(self.btnCancel)
        bottom.addWidget(self.btnRegister)
        root.addLayout(bottom)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.grabFrame)
        self.cam.start()

    def done(self, r):
        self.timer.stop()
        self.cam.stop()
        super().done(r)

    def updateLabels(self):
        self.faceLabel.setText(f"{len(self.faces)} face images (need 10+ with a clear face)")
        self.voiceLabel.setText(f"{len(self.clips)} voice clips")

    def captureFace(self):
        if not self.cam.start():
            self.status.setText("No camera. Add image files instead.")
            return
        self.ticks = 0
        self.faces = []
        self.btnCapture.setEnabled(False)
        self.status.setText("Capturing... look at the camera and move your head slightly.")
        self.timer.start(150)

    def grabFrame(self):
        self.ticks += 1
        f = self.cam.frame
        if f is not None and self.c.face.detectFace(f) is not None:
            self.faces.append(f.copy())
        self.updateLabels()
        if len(self.faces) >= 14 or self.ticks >= 80:
            self.timer.stop()
            self.btnCapture.setEnabled(True)
            self.status.setText("Capture finished." if len(self.faces) >= 10 else
                                "Not enough clear faces. Improve the light and try again.")

    def addFaceFiles(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose face images", "", "Images (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.tif *.tiff)")
        for p in paths:
            img = cv2.imread(p)
            if img is not None:
                self.faces.append(img)
        self.updateLabels()

    def recordClips(self):
        self.btnRecord.setEnabled(False)
        self.status.setText("Recording 3 clips. Speak now...")

        def work():
            import time
            out = []
            for _ in range(3):
                out.append(recordVoice(3.0))
                time.sleep(0.3)
            return out

        def ok(clips):
            self.clips = clips
            self.btnRecord.setEnabled(True)
            self.status.setText("Voice recorded.")
            self.updateLabels()

        def bad(msg):
            self.btnRecord.setEnabled(True)
            self.status.setText(msg)

        runAsync(self, work, ok, bad)

    def addAudioFiles(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose voice clips", "", "Audio (*.wav)")
        for p in paths:
            guard(self, lambda p=p: self.clips.append(readAudioFile(p)))
        self.updateLabels()

    def submit(self):
        self.btnRegister.setEnabled(False)
        self.status.setText("Creating your profile and training the YOLO face model. This can take up to a minute...")
        name, faces, clips = self.name.text(), list(self.faces), list(self.clips)

        def ok(user):
            self.btnRegister.setEnabled(True)
            QMessageBox.information(self, "Smart Bookstore", f"Account '{user.username}' created. You can log in now.")
            self.accept()

        def bad(msg):
            self.btnRegister.setEnabled(True)
            self.status.setText("")
            QMessageBox.warning(self, "Smart Bookstore", msg)

        runAsync(self, lambda: self.c.register(name, faces or None, clips or None, self.userType), ok, bad)


class LoginPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 24, 30, 24)
        outer.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(1000)
        cl = QHBoxLayout(card)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        brand = QFrame()
        brand.setObjectName("brandPanel")
        brand.setFixedWidth(300)
        bl = QVBoxLayout(brand)
        bl.setContentsMargins(28, 36, 28, 36)
        bl.addWidget(label("Smart Bookstore", "brandBig", True))
        bl.addWidget(label("Your next favourite book, found by AI.", None, True))
        bl.addSpacing(20)
        for t in ("Sign in with your face or voice", "Top 3 picks made for you", "Chat with the store any time",
                  "Tell us your mood, get a book"):
            bl.addWidget(label("\u2713  " + t, None, True))
        bl.addStretch()
        cl.addWidget(brand)
        form = QVBoxLayout()
        form.setContentsMargins(34, 30, 34, 30)
        form.setSpacing(8)
        form.addWidget(label("Welcome back", "h1"))
        form.addWidget(label("Registered customers and the super user sign in with a face or voice sample.", "muted", True))
        self.banner = label("First run: there is no super user yet. Create one to start managing the store.", "banner", True)
        self.btnSetup = QPushButton("Create super user")
        self.btnSetup.clicked.connect(self.setup)
        form.addWidget(self.banner)
        form.addWidget(self.btnSetup)
        self.cam = CameraWidget(self.c.face.detector)
        form.addWidget(self.cam, 0, Qt.AlignHCenter)
        self.status = label("", "muted", True)
        form.addWidget(self.status)
        cols = QHBoxLayout()
        cols.setSpacing(18)
        faceCol = QVBoxLayout()
        faceCol.addWidget(label("Face", "h2"))
        b1 = QPushButton("Sign in with camera")
        b1.clicked.connect(self.faceCamera)
        b2 = secondary(QPushButton("Use an image file..."))
        b2.clicked.connect(self.faceFile)
        faceCol.addWidget(b1)
        faceCol.addWidget(b2)
        voiceCol = QVBoxLayout()
        voiceCol.addWidget(label("Voice", "h2"))
        b3 = QPushButton("Sign in with voice (3 s)")
        b3.clicked.connect(self.voiceMic)
        b4 = secondary(QPushButton("Use an audio file (.wav)..."))
        b4.clicked.connect(self.voiceFile)
        voiceCol.addWidget(b3)
        voiceCol.addWidget(b4)
        cols.addLayout(faceCol)
        cols.addLayout(voiceCol)
        form.addLayout(cols)
        form.addSpacing(6)
        bottom = QHBoxLayout()
        b5 = secondary(QPushButton("Register a new account"))
        b5.clicked.connect(self.register)
        b6 = secondary(QPushButton("Continue as visitor"))
        b6.clicked.connect(lambda: self.win.go("home"))
        bottom.addWidget(b5)
        bottom.addWidget(b6)
        form.addLayout(bottom)
        cl.addLayout(form, 1)
        row.addWidget(card)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch()

    def refresh(self):
        setup = self.c.needsSetup()
        self.banner.setVisible(setup)
        self.btnSetup.setVisible(setup)
        self.status.setText("")
        self.cam.start()

    def leave(self):
        self.cam.stop()

    def finish(self, user):
        self.win.afterLogin(user)

    def attempt(self, kind, getSample):
        def work():
            return self.c.login(kind, getSample())

        def bad(msg):
            self.status.setText(msg)
            self.status.setObjectName("bad")
            self.status.setStyleSheet("")
            QMessageBox.warning(self, "Smart Bookstore", msg)

        runAsync(self, work, self.finish, bad)

    def faceCamera(self):
        if not self.cam.start() or self.cam.frame is None:
            QMessageBox.information(self, "Smart Bookstore", "Camera not ready. Use an image file instead.")
            return
        frame = self.cam.frame.copy()
        self.attempt("face", lambda: frame)

    def faceFile(self):
        p, _ = QFileDialog.getOpenFileName(self, "Choose a face image", "", "Images (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.tif *.tiff)")
        if p:
            self.attempt("face", lambda: readImageFile(p))

    def voiceMic(self):
        self.status.setText("Recording... speak now.")
        self.attempt("voice", lambda: recordVoice(3.0))

    def voiceFile(self):
        p, _ = QFileDialog.getOpenFileName(self, "Choose a voice clip", "", "Audio (*.wav)")
        if p:
            self.attempt("voice", lambda: readAudioFile(p))

    def register(self):
        self.cam.stop()
        EnrollDialog(self.win, "RC").exec()
        self.refresh()

    def setup(self):
        self.cam.stop()
        EnrollDialog(self.win, "SU").exec()
        self.refresh()


class BookCard(QFrame):
    def __init__(self, win, book):
        super().__init__()
        self.setObjectName("card")
        self.win = win
        self.book = book
        self.setFixedWidth(210)
        lay = QVBoxLayout(self)
        cover = QLabel()
        cover.setAlignment(Qt.AlignCenter)
        cover.setPixmap(coverPixmap(win.c, book, 170, 240))
        lay.addWidget(cover)
        t = label(book.title, "h2", True)
        lay.addWidget(t)
        lay.addWidget(label(book.author, "muted", True))
        lay.addWidget(label(f"{book.category} · {money(book.price)}"))
        if book.ratingCount:
            lay.addWidget(label(f"{stars(book.avgRating)} ({book.ratingCount})", "muted"))
        btn = QPushButton("Open")
        btn.clicked.connect(lambda: win.openBook(book.bookId))
        lay.addWidget(btn)


class HomePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        left = QVBoxLayout()
        left.setSpacing(10)
        hero = QFrame()
        hero.setObjectName("hero")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(28, 24, 28, 24)
        hl.addWidget(label("Find your next great read", "heroTitle", True))
        hl.addWidget(label("Search the shelves, ask the store assistant, or tell us your mood.", None, True))
        sr = QHBoxLayout()
        self.heroSearch = QLineEdit()
        self.heroSearch.setPlaceholderText("Search by title, author or topic...")
        self.heroSearch.returnPressed.connect(self.heroGo)
        heroBtn = QPushButton("Search")
        heroBtn.clicked.connect(self.heroGo)
        sr.addWidget(self.heroSearch, 1)
        sr.addWidget(heroBtn)
        hl.addLayout(sr)
        left.addWidget(hero)
        head = QHBoxLayout()
        self.heading = label("", "h1")
        head.addWidget(self.heading)
        head.addStretch()
        viewAll = QPushButton("View all books")
        viewAll.setObjectName("link")
        viewAll.setCursor(Qt.PointingHandCursor)
        viewAll.clicked.connect(lambda: self.win.go("browse"))
        head.addWidget(viewAll)
        left.addLayout(head)
        self.sub = label("", "muted", True)
        left.addWidget(self.sub)
        self.cards = QHBoxLayout()
        left.addLayout(self.cards)
        self.info = label("", "muted", True)
        left.addWidget(self.info)
        left.addStretch()
        root.addLayout(left, 3)
        chat = QFrame()
        chat.setObjectName("card")
        cl = QVBoxLayout(chat)
        cl.addWidget(label("Chat with the store", "h2"))
        self.log = QTextBrowser()
        self.log.append("<p><b>Store:</b> " + html.escape(GREETING) + "</p>")
        cl.addWidget(self.log, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask about the store, books, or tell me your mood...")
        self.input.returnPressed.connect(self.send)
        self.btn = QPushButton("Send")
        self.btn.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(self.btn)
        cl.addLayout(row)
        chat.setMinimumWidth(380)
        root.addWidget(chat, 2)

    def refresh(self):
        while self.cards.count():
            w = self.cards.takeAt(0).widget()
            if w:
                w.deleteLater()
        user = self.c.refreshUser()
        if user.type in ("RC", "VC"):
            self.heading.setText(f"Recommended for you, {user.username}")
            self.sub.setText("Top 3 picks based on what you browsed and bought.")
            self.info.setText(f"Balance {money(user.balance())} · Purchases {user.purchaseCount} · Status {user.status}")
        else:
            self.heading.setText("Most popular right now")
            self.sub.setText("Top 3 books by purchases and views.")
            self.info.setText("Sign in to get personal recommendations." if user.type == "VS" else "Signed in as super user.")
        for b in self.c.topThree():
            self.cards.addWidget(BookCard(self.win, b))
        self.cards.addStretch()

    def heroGo(self):
        text = self.heroSearch.text().strip()
        self.heroSearch.clear()
        self.win.go("browse")
        page = self.win.pages["browse"]
        page.keywords.setText(text)
        if text:
            page.search()

    def send(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.log.append(f"<p><b>You:</b> {html.escape(text)}</p>")
        self.btn.setEnabled(False)

        def ok(reply):
            self.btn.setEnabled(True)
            body = html.escape(reply.text).replace("\n", "<br>")
            self.log.append(f"<p><b>Store:</b> {body}</p>")

        def bad(msg):
            self.btn.setEnabled(True)
            self.log.append(f"<p><b>Store:</b> {html.escape(msg)}</p>")

        runAsync(self, lambda: self.c.chat(text), ok, bad)


class QuoteDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.c = win.c
        self.hits = []
        self.setWindowTitle("Name that quote")
        self.resize(760, 600)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Name that quote", "h1"))
        lay.addWidget(label("Type or paste a line you remember. We search the full text of every book in the store.",
                            "muted", True))
        self.input = QTextEdit()
        self.input.setFixedHeight(80)
        self.input.setPlaceholderText("It is a truth universally acknowledged...")
        lay.addWidget(self.input)
        row = QHBoxLayout()
        self.go = QPushButton("Find the book")
        self.go.clicked.connect(self.find)
        row.addWidget(self.go)
        row.addStretch()
        lay.addLayout(row)
        self.results = QListWidget()
        self.results.setMaximumHeight(150)
        self.results.currentRowChanged.connect(self.showPassage)
        lay.addWidget(self.results)
        self.passage = QTextBrowser()
        lay.addWidget(self.passage, 1)
        row = QHBoxLayout()
        self.openBtn = QPushButton("Open this book")
        self.openBtn.clicked.connect(self.openBook)
        self.openBtn.setEnabled(False)
        close = secondary(QPushButton("Close"))
        close.clicked.connect(self.accept)
        row.addWidget(self.openBtn)
        row.addStretch()
        row.addWidget(close)
        lay.addLayout(row)

    def find(self):
        quote = self.input.toPlainText().strip()
        self.go.setEnabled(False)
        self.results.clear()
        self.passage.setHtml("<p style='color:#6b6b6b'>Searching the shelves...</p>")

        def ok(hits):
            self.go.setEnabled(True)
            self.hits = hits
            if not hits:
                self.passage.setHtml("<p>No book matched that quote. Try a longer or different line.</p>")
                self.openBtn.setEnabled(False)
                return
            for h in hits:
                kind = "exact match" if h["exact"] else "close match"
                self.results.addItem(f"{h['book'].title} - {h['book'].author}  ({kind})")
            self.results.setCurrentRow(0)

        def bad(msg):
            self.go.setEnabled(True)
            self.passage.setHtml(f"<p>{html.escape(msg)}</p>")

        runAsync(self, lambda: self.c.findQuote(quote), ok, bad)

    def showPassage(self, row):
        self.openBtn.setEnabled(0 <= row < len(self.hits))
        if 0 <= row < len(self.hits):
            hit = self.hits[row]
            if hit["owned"]:
                self.passage.setPlainText(hit["passage"])
            else:
                self.passage.setHtml("<p>This line is in <b>" + html.escape(hit["book"].title) +
                                     "</b>. Buy the book to read the passage.</p>")

    def openBook(self):
        row = self.results.currentRow()
        if 0 <= row < len(self.hits):
            bid = self.hits[row]["book"].bookId
            self.accept()
            self.win.openBook(bid)


class BookTile(QFrame):
    def __init__(self, win, book, match=None, owned=False):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.PointingHandCursor)
        self.win = win
        self.book = book
        self.setFixedSize(190, 376)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 12)
        lay.setSpacing(4)
        cover = QLabel()
        cover.setAlignment(Qt.AlignCenter)
        cover.setFixedHeight(240)
        cover.setPixmap(coverPixmap(win.c, book, 168, 240))
        lay.addWidget(cover)
        for text, name in ((book.title, "tileTitle"), (book.author, "tileAuthor")):
            l = label(text, name, True)
            l.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            lay.addWidget(l)
        price = label(money(book.price), "tilePrice")
        price.setAlignment(Qt.AlignCenter)
        lay.addWidget(price)
        extra = []
        if book.ratingCount:
            extra.append(f"{stars(book.avgRating)} ({book.ratingCount})")
        if owned:
            extra.append("Owned")
        if match is not None:
            extra.append(f"{match * 100:.0f}% match")
        if extra:
            e = label("  ".join(extra), "muted")
            e.setAlignment(Qt.AlignCenter)
            lay.addWidget(e)
        lay.addStretch()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.win.openBook(self.book.bookId)


class BrowsePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.addWidget(label("Browse and search", "h1"))
        f = QHBoxLayout()
        self.category = QComboBox()
        self.author = QComboBox()
        self.yearFrom = QLineEdit()
        self.yearFrom.setPlaceholderText("From year")
        self.yearTo = QLineEdit()
        self.yearTo.setPlaceholderText("To year")
        self.sort = QComboBox()
        for name, key in [("Title", "title"), ("Year", "year"), ("Rating", "rating"), ("Price", "price"),
                          ("Author", "author")]:
            self.sort.addItem(name, key)
        for w in (self.category, self.author, self.yearFrom, self.yearTo, self.sort):
            f.addWidget(w)
        go = QPushButton("Filter")
        go.clicked.connect(self.filter)
        f.addWidget(go)
        root.addLayout(f)
        s = QHBoxLayout()
        self.keywords = QLineEdit()
        self.keywords.setPlaceholderText("Search by keywords (title, author, topic)...")
        self.keywords.returnPressed.connect(self.search)
        b = QPushButton("Search")
        b.clicked.connect(self.search)
        pic = secondary(QPushButton("Search by picture..."))
        pic.clicked.connect(self.searchPicture)
        self.quoteBtn = secondary(QPushButton("Name that quote..."))
        self.quoteBtn.clicked.connect(self.win.openQuote)
        reset = secondary(QPushButton("Reset"))
        reset.clicked.connect(self.reset)
        s.addWidget(self.keywords, 1)
        s.addWidget(b)
        s.addWidget(pic)
        s.addWidget(self.quoteBtn)
        s.addWidget(reset)
        root.addLayout(s)
        self.tiles = []
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.holder = QWidget()
        self.grid = QGridLayout(self.holder)
        self.grid.setSpacing(16)
        self.scroll.setWidget(self.holder)
        root.addWidget(self.scroll, 1)
        self.note = label("Click a book to open it.", "muted")
        root.addWidget(self.note)

    def refresh(self):
        cats, auths = self.c.catalog.categories(), self.c.catalog.authors()
        cc, ca = self.category.currentText(), self.author.currentText()
        self.category.clear()
        self.category.addItem("All categories", "")
        for x in cats:
            self.category.addItem(x, x)
        self.author.clear()
        self.author.addItem("All authors", "")
        for x in auths:
            self.author.addItem(x, x)
        i = self.category.findText(cc)
        self.category.setCurrentIndex(max(i, 0))
        j = self.author.findText(ca)
        self.author.setCurrentIndex(max(j, 0))
        self.filter()

    def show(self, books, matches=None):
        for t in self.tiles:
            self.grid.removeWidget(t)
            t.hide()
            t.setParent(None)
            t.deleteLater()
        owned = self.c.ownedBookIds()
        self.tiles = [BookTile(self.win, b, matches.get(b.bookId) if matches else None, b.bookId in owned)
                      for b in books]
        self.layoutTiles()
        self.note.setText(f"{len(books)} book(s). Click a book to open it." if books else "No books found.")

    def layoutTiles(self):
        width = self.scroll.viewport().width() or self.width()
        cols = max(1, (width - 8) // 206)
        for i, t in enumerate(self.tiles):
            self.grid.addWidget(t, i // cols, i % cols)
        rows = (len(self.tiles) + cols - 1) // cols
        self.grid.setRowStretch(rows, 1)
        self.grid.setColumnStretch(cols, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layoutTiles()

    def filter(self):
        def years(w):
            t = w.text().strip()
            if not t:
                return None
            try:
                return int(t)
            except ValueError:
                raise BookstoreError("Years must be whole numbers.")

        guard(self, lambda: self.show(self.c.browse(self.category.currentData() or "", self.author.currentData() or "",
                                                    years(self.yearFrom), years(self.yearTo), self.sort.currentData())))

    def search(self):
        text = self.keywords.text().strip()
        if not text:
            self.filter()
            return
        guard(self, lambda: self.show(self.c.search(text)))

    def searchPicture(self):
        p, _ = QFileDialog.getOpenFileName(self, "Choose a cover or figure picture", "", "Images (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.tif *.tiff)")
        if not p:
            return

        def go():
            hits = self.c.searchImage(readImageFile(p))
            self.show([b for b, _ in hits], {b.bookId: s for b, s in hits})
            if not hits:
                self.note.setText("No similar cover found.")

        guard(self, go)

    def reset(self):
        self.keywords.clear()
        self.yearFrom.clear()
        self.yearTo.clear()
        self.category.setCurrentIndex(0)
        self.author.setCurrentIndex(0)
        self.filter()


class ReaderView(QTextBrowser):
    WIDTH = 760

    def resizeEvent(self, event):
        super().resizeEvent(event)
        m = max(16, (self.width() - self.WIDTH) // 2)
        self.setViewportMargins(m, 0, m, 0)


class ReaderDialog(QDialog):
    def __init__(self, parent, book, text, speaker=None):
        super().__init__(parent)
        self.speaker = speaker or Speaker()
        self.chapterPos = []
        self.setWindowTitle(f"{book.title} - {book.author}")
        self.resize(1040, 720)
        lay = QVBoxLayout(self)
        lay.addWidget(label(book.title, "h1", True))
        lay.addWidget(label(f"{book.author} · {book.year}", "muted"))
        body = QHBoxLayout()
        self.chapters = QListWidget()
        self.chapters.setFixedWidth(230)
        self.chapters.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chapters.setTextElideMode(Qt.ElideRight)
        self.chapters.currentRowChanged.connect(self.jump)
        body.addWidget(self.chapters)
        self.view = ReaderView()
        self.view.setFrameShape(QTextBrowser.NoFrame)
        font = self.view.font()
        font.setFamily("Georgia")
        font.setPointSize(15)
        self.view.setFont(font)
        self.view.document().setDocumentMargin(18)
        titles = []
        if text:
            page, titles = formatBook(text)
            self.view.setHtml(page)
        else:
            self.view.setHtml(f"<p>{html.escape(book.description)}</p>"
                              "<p style='color:#6b6b6b'>The full text of this book has not been downloaded yet. "
                              "Run <b>python -m smartbookstore.fetch_texts</b> to add it.</p>")
        body.addWidget(self.view, 1)
        lay.addLayout(body, 1)
        self.locate(titles)
        self.chapters.setVisible(bool(self.chapterPos))
        self.startPos = None
        self.view.cursorPositionChanged.connect(self.moved)
        self.where = label("", "muted")
        lay.addWidget(self.where)
        row = QHBoxLayout()
        smaller = secondary(QPushButton("A-"))
        bigger = secondary(QPushButton("A+"))
        smaller.clicked.connect(lambda: self.view.zoomOut(1))
        bigger.clicked.connect(lambda: self.view.zoomIn(1))
        self.voiceBox = QComboBox()
        self.speedBox = QComboBox()
        self.speedBox.addItems(list(RATES))
        self.speedBox.setCurrentText("Normal")
        self.speedBox.currentTextChanged.connect(lambda t: setattr(self.speaker, "rate", RATES[t]))
        self.voiceBox.currentTextChanged.connect(self.pickVoice)
        names = self.speaker.voices()
        self.voiceBox.addItems(names)
        saved = QSettings("SmartBookstore", "reader").value("voice", "")
        pick = saved if saved in names else (names[0] if names else "")
        if pick:
            self.voiceBox.setCurrentText(pick)
            self.speaker.voice = pick
        can = bool(text) and self.speaker.available()
        self.voiceBox.setVisible(bool(names) and can)
        self.speedBox.setVisible(can)
        self.listenBtn = QPushButton("Listen from here")
        self.listenBtn.clicked.connect(self.listen)
        self.listenBtn.setVisible(can)
        self.stopBtn = secondary(QPushButton("Stop"))
        self.stopBtn.clicked.connect(self.stopListening)
        self.stopBtn.setVisible(False)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addWidget(smaller)
        row.addWidget(bigger)
        row.addWidget(self.listenBtn)
        row.addWidget(self.stopBtn)
        row.addWidget(self.voiceBox)
        row.addWidget(self.speedBox)
        row.addStretch()
        row.addWidget(close)
        lay.addLayout(row)
        if can:
            self.where.setText("Click any paragraph or pick a chapter, then press Listen from here. "
                               "Selected text is read on its own.")
            if names and not any(rankVoice(n) < 2 for n in names):
                lay.addWidget(label("For a natural voice: System Settings > Accessibility > Spoken Content > "
                                    "System Voice > Manage Voices, then download a Premium voice such as Ava or Zoe. "
                                    "Reopen the reader after.", "muted", True))
        self.finished.connect(lambda *_: self.speaker.stop())

    def locate(self, titles):
        doc = self.view.document()
        block = doc.begin()
        i = 0
        while block.isValid() and i < len(titles):
            flat = " ".join(block.text().replace("\u2028", " ").split())
            want = " ".join(titles[i].replace(" - ", " ").replace("_", "").split())
            if flat and flat == want:
                self.chapterPos.append((titles[i], block))
                self.chapters.addItem(titles[i])
                self.chapters.item(i).setToolTip(titles[i])
                i += 1
            block = block.next()

    def jump(self, row):
        if not 0 <= row < len(self.chapterPos):
            return
        block = self.chapterPos[row][1]
        top = self.view.document().documentLayout().blockBoundingRect(block).top()
        self.view.verticalScrollBar().setValue(int(top) - 8)
        cur = self.view.textCursor()
        cur.setPosition(block.position())
        self.view.blockSignals(True)
        self.view.setTextCursor(cur)
        self.view.blockSignals(False)
        self.startPos = block.position()
        self.where.setText(f"Listening will start at: {self.chapterPos[row][0]}")

    def moved(self):
        cur = self.view.textCursor()
        if cur.hasSelection():
            return
        self.startPos = cur.block().position()
        snippet = cur.block().text().strip().replace("\n", " ")
        if snippet:
            self.where.setText("Listening will start at: " + (snippet[:70] + "..." if len(snippet) > 70 else snippet))

    def startText(self):
        chosen = self.view.textCursor().selectedText().replace("\u2029", "\n").replace("\u2028", " ")
        if chosen.strip():
            return chosen
        full = self.view.toPlainText()
        if self.startPos is not None:
            return full[self.startPos:]
        top = self.view.cursorForPosition(QPoint(10, 10)).block().position()
        return full[top:]

    def pickVoice(self, name):
        if name:
            self.speaker.voice = name
            QSettings("SmartBookstore", "reader").setValue("voice", name)

    def listen(self):
        if self.speaker.start(self.startText()):
            self.stopBtn.setVisible(True)

    def stopListening(self):
        self.speaker.stop()
        self.stopBtn.setVisible(False)


def openReader(owner, controller, bookId):
    def go():
        book, text = controller.readBook(bookId)
        ReaderDialog(owner, book, text).exec()

    guard(owner, go)


class BookPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        self.bookId = None
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        left = QVBoxLayout()
        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignTop)
        left.addWidget(self.cover)
        self.readBtn = QPushButton("Read this book")
        self.readBtn.clicked.connect(self.readBook)
        left.addWidget(self.readBtn)
        self.addBtn = QPushButton("Add to cart")
        self.addBtn.clicked.connect(self.addToCart)
        left.addWidget(self.addBtn)
        self.stockNote = label("", "muted")
        left.addWidget(self.stockNote)
        back = secondary(QPushButton("Back to browse"))
        back.clicked.connect(lambda: self.win.go("browse"))
        left.addWidget(back)
        left.addStretch()
        root.addLayout(left)
        right = QVBoxLayout()
        self.title = label("", "h1", True)
        self.meta = label("", "muted", True)
        self.rating = label("")
        self.status = label("", "banner", True)
        self.desc = label("", wrap=True)
        for w in (self.title, self.meta, self.rating, self.status, self.desc):
            right.addWidget(w)
        right.addWidget(label("Comments", "h2"))
        self.comments = QTextBrowser()
        right.addWidget(self.comments, 1)
        form = QHBoxLayout()
        self.stars = QComboBox()
        for i in range(5, 0, -1):
            self.stars.addItem(f"{stars(i)}  {i}", i)
        self.text = QLineEdit()
        self.text.setPlaceholderText("Write a comment...")
        self.text.returnPressed.connect(self.post)
        post = QPushButton("Post")
        post.clicked.connect(self.post)
        form.addWidget(self.stars)
        form.addWidget(self.text, 1)
        form.addWidget(post)
        right.addLayout(form)
        root.addLayout(right, 1)

    def load(self, bookId, countView=True):
        self.bookId = bookId
        book, comments = self.c.openBook(bookId, countView)
        self.cover.setPixmap(coverPixmap(self.c, book, 220, 330))
        self.title.setText(book.title)
        self.meta.setText(f"{book.author} · {book.category} · {book.year} · {money(book.price)}")
        self.rating.setText(f"{stars(book.avgRating)}  {book.avgRating:.1f} from {book.ratingCount} rating(s)"
                            if book.ratingCount else "No ratings yet")
        self.desc.setText(book.description)
        user = self.c.user
        flag = {"NO_ORDER": "On the no-order list (average rating below 2).",
                "TO_ORDER": "On the to-order list (average rating above 4)."}.get(book.listStatus, "")
        self.status.setText(flag)
        self.status.setVisible(bool(flag) and user.type == "SU")
        canRead = user.canAccess("read")
        owns = canRead and self.c.ownsBook(book.bookId)
        canBuy = user.canAccess("cart") and not (owns and user.type != "SU")
        self.addBtn.setVisible(canBuy)
        stock = self.c.stockOf(book.bookId)
        inCart = self.c.session.cart.quantityOf(book.bookId) > 0
        self.addBtn.setEnabled(stock > 0 and not inCart)
        self.addBtn.setText("Out of stock" if stock <= 0 else "In your cart" if inCart else "Add to cart")
        self.stockNote.setText("" if not canBuy else "Out of stock" if stock <= 0 else
                               f"Only {stock} left" if stock <= 5 else "")
        self.stockNote.setVisible(bool(self.stockNote.text()))
        self.readBtn.setEnabled(owns)
        if owns:
            self.readBtn.setText("You own this book - Read" if user.type != "SU" else "Read this book")
        elif canRead:
            self.readBtn.setText("Buy this book to read it")
        else:
            self.readBtn.setText("Sign in and buy to read")
        self.renderComments(comments)
        return book

    def readBook(self):
        openReader(self, self.c, self.bookId)

    def refresh(self):
        if self.bookId is not None:
            guard(self, lambda: self.load(self.bookId, False))

    def renderComments(self, comments):
        if not comments:
            self.comments.setHtml("<p style='color:#5b667a'>No comments yet. Be the first.</p>")
            return
        parts = []
        for c in comments:
            badge = " <i>(verified buyer)</i>" if c.weight > 1 else ""
            parts.append(f"<p><b>{html.escape(c.username or 'Visitor')}</b>{badge} · {stars(c.stars)} · "
                         f"<span style='color:#5b667a'>{c.postedAt[:10]}</span><br>{html.escape(c.shownText)}</p>")
        self.comments.setHtml("".join(parts))

    def addToCart(self):
        def go():
            if self.c.session.cart.quantityOf(self.bookId):
                raise BookstoreError("This book is already in your cart.")
            self.c.addToCart(self.bookId)
            self.win.updateNav()
            self.load(self.bookId, False)
            QMessageBox.information(self, "Smart Bookstore", "Added to your cart.")

        guard(self, go)

    def post(self):
        text = self.text.text()

        def go():
            res = self.c.postComment(self.bookId, self.stars.currentData(), text)
            self.text.clear()
            if res.status == "BLOCKED":
                msg = "Your comment was blocked because it has more than 3 taboo words."
                if res.penalty == "SUSPENDED":
                    msg += "\nYou now have more than 2 warnings and your account is suspended."
                elif res.penalty == "DEMOTED":
                    msg += "\nYou received a warning and were demoted to a regular customer (no VIP discount)."
                elif res.penalty == "WARNED":
                    msg += "\nYou received 1 warning."
                QMessageBox.warning(self, "Comment blocked", msg)
            self.win.updateNav()
            if self.c.user.userId == 0 and res.penalty == "SUSPENDED":
                self.win.go("login")
                return
            self.load(self.bookId, False)

        guard(self, go)


class CartPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.addWidget(label("Your cart", "h1"))
        self.table = makeTable(["Title", "Qty", "Price"], 0)
        self.table.setSelectionMode(QAbstractItemView.MultiSelection)
        root.addWidget(self.table, 1)
        row = QHBoxLayout()
        rm = secondary(QPushButton("Remove selected"))
        rm.clicked.connect(self.remove)
        row.addWidget(rm)
        row.addStretch()
        box = QVBoxLayout()
        self.sub = label("")
        self.disc = label("")
        self.total = label("", "h2")
        self.bal = label("")
        for w in (self.sub, self.disc, self.total, self.bal):
            box.addWidget(w)
        row.addLayout(box)
        root.addLayout(row)
        root.addSpacing(8)
        self.checkoutBtn = QPushButton("Checkout")
        self.checkoutBtn.clicked.connect(self.checkout)
        root.addWidget(self.checkoutBtn)

    def refresh(self):
        user = self.c.refreshUser()
        cart = self.c.session.cart
        rows = [[b.title, q, money(b.price * q)] for b, q in cart.items.values()]
        fillTable(self.table, rows, list(cart.items.keys()))
        sub, disc, total = self.c.cartPricing()
        self.sub.setText(f"Subtotal: {money(sub)}")
        self.disc.setText(f"VIP discount: -{money(disc)}" if user.type == "VC" else "VIP discount: none")
        self.total.setText(f"Total: {money(total)}")
        short = total > user.balance() and total > 0
        self.bal.setText(f"Account balance: {money(user.balance())}" +
                         ("  (not enough: a $1 fine will apply)" if short else ""))
        self.bal.setObjectName("bad" if short else "")
        self.bal.setStyleSheet("color:#b3261e;font-weight:600;" if short else "")
        self.checkoutBtn.setEnabled(bool(cart.items))

    def remove(self):
        ids = selectedIds(self.table)
        for bid in ids:
            self.c.removeFromCart(bid)
        if ids:
            self.win.updateNav()
            self.refresh()

    def checkout(self):
        def go():
            res = self.c.checkout()
            self.win.updateNav()
            if res.status == "PAID":
                msg = f"Order placed. You paid {money(res.total)}. New balance: {money(res.balance)}."
                if res.promotedTo == "VC":
                    msg += "\nYou are now a VIP customer: 10% off every purchase."
                QMessageBox.information(self, "Smart Bookstore", msg)
                self.refresh()
            else:
                msg = f"Not enough money. The order was cancelled and a $1 fine was charged. Balance: {money(res.balance)}."
                if res.suspended:
                    msg += "\nYour balance is negative, so your account is suspended. Ask the super user to reopen it."
                QMessageBox.warning(self, "Smart Bookstore", msg)
                if res.suspended:
                    self.win.go("login")
                else:
                    self.refresh()

        guard(self, go)


class AccountPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.addWidget(label("My account", "h1"))
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        overview = QWidget()
        root = QVBoxLayout(overview)
        root.setContentsMargins(0, 10, 0, 0)
        self.info = label("", wrap=True)
        root.addWidget(self.info)
        row = QHBoxLayout()
        self.amount = QDoubleSpinBox()
        self.amount.setRange(1, 1000)
        self.amount.setValue(10)
        self.amount.setPrefix("$ ")
        self.add = QPushButton("Request funds")
        self.add.clicked.connect(self.requestFunds)
        row.addWidget(self.amount)
        row.addWidget(self.add)
        row.addStretch()
        root.addLayout(row)
        self.requestNote = label("The super user has to approve a request before the money reaches your balance.", "muted", True)
        root.addWidget(self.requestNote)
        self.requests = makeTable(["Request", "Date", "Amount", "Status"], 1)
        self.requests.setMaximumHeight(130)
        root.addWidget(self.requests)
        self.historyLabel = label("Order history", "h2")
        root.addWidget(self.historyLabel)
        self.table = makeTable(["Order", "Date", "Total", "Result", "Items"], 4)
        root.addWidget(self.table, 1)
        self.overviewLayout = root
        self.tailIndex = root.count()
        root.addStretch(0)
        self.tabs.addTab(overview, "Overview")
        shelf = QWidget()
        sl = QVBoxLayout(shelf)
        sl.setContentsMargins(0, 10, 0, 0)
        self.shelfNote = label("Books you have bought. Double-click one to read it.", "muted", True)
        sl.addWidget(self.shelfNote)
        self.shelf = QListWidget()
        self.shelf.setViewMode(QListWidget.IconMode)
        self.shelf.setIconSize(QSize(130, 186))
        self.shelf.setResizeMode(QListWidget.Adjust)
        self.shelf.setMovement(QListWidget.Static)
        self.shelf.setSpacing(14)
        self.shelf.setWordWrap(True)
        self.shelf.setGridSize(QSize(170, 262))
        self.shelf.itemDoubleClicked.connect(lambda _: self.readSelected())
        sl.addWidget(self.shelf, 1)
        self.readBtn = QPushButton("Read selected book")
        self.readBtn.clicked.connect(self.readSelected)
        sl.addWidget(self.readBtn, 0, Qt.AlignLeft)
        self.shelfIds = []
        self.tabs.addTab(shelf, "My books")

    def loadShelf(self):
        self.shelf.clear()
        self.shelfIds = []
        books = self.c.ownedBooks()
        for b in books:
            item = QListWidgetItem(QIcon(coverPixmap(self.c, b, 130, 186)), f"{b.title}\n{b.author}")
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
            item.setSizeHint(QSize(170, 262))
            self.shelf.addItem(item)
            self.shelfIds.append(b.bookId)
        self.shelfNote.setText("Books you have bought. Double-click one to read it." if books
                               else "You have not bought any books yet. Books you buy show up here.")
        self.readBtn.setVisible(bool(books))

    def readSelected(self):
        row = self.shelf.currentRow()
        if 0 <= row < len(self.shelfIds):
            openReader(self, self.c, self.shelfIds[row])
        else:
            QMessageBox.information(self, "Smart Bookstore", "Pick a book first.")

    def refresh(self):
        u = self.c.refreshUser()
        has = bool(u.account)
        self.tabs.setTabVisible(1, has)
        self.historyLabel.setVisible(has)
        self.overviewLayout.setStretch(self.tailIndex, 0 if has else 1)
        self.info.setAlignment(Qt.AlignTop)
        if has:
            self.loadShelf()
        self.add.setVisible(has)
        self.amount.setVisible(has)
        self.table.setVisible(has)
        self.requests.setVisible(has)
        self.requestNote.setVisible(has)
        if not has:
            self.info.setText(f"Signed in as {u.username} ({u.type}). Super users have no shopping account.")
            return
        self.info.setText(
            f"<b>{html.escape(u.username)}</b> · {'VIP customer (10% off)' if u.type == 'VC' else 'Registered customer'}"
            f"<br>Balance: {money(u.balance())} · Status: {u.status}<br>"
            f"Purchases: {u.purchaseCount} · Total spent: {money(u.totalSpent)} · Warnings: {u.warningCount}")
        rows = [[o["orderId"], o["date"], money(o["total"]), "Paid" if o["result"] == "PAID" else "Cancelled (fined)",
                 o["items"]] for o in self.c.orderHistory()]
        fillTable(self.table, rows)
        mine = self.c.myFundRequests()
        fillTable(self.requests, [[r[0], r[4], money(float(r[2])), r[3].title()] for r in reversed(mine)])

    def requestFunds(self):
        def go():
            self.c.requestFunds(self.amount.value())
            QMessageBox.information(self, "Request sent", "Your request was sent to the super user.")
            self.refresh()

        guard(self, go)


class AdminPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.c = win.c
        self.coverPath = ""
        self.textPath = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.addWidget(label("Super user panel", "h1"))
        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        add = QWidget()
        form = QFormLayout(add)
        self.fTitle, self.fAuthor, self.fYear, self.fPrice = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.fCategory = QComboBox()
        self.fCategory.setEditable(True)
        self.fDesc = QTextEdit()
        self.fDesc.setFixedHeight(80)
        self.fCover = QPushButton("Choose cover image (optional)...")
        self.fCover.clicked.connect(self.pickCover)
        self.fText = QPushButton("Choose book text file (optional)...")
        self.fText.clicked.connect(self.pickText)
        save = QPushButton("Add book")
        save.clicked.connect(self.addBook)
        for name, w in [("Title", self.fTitle), ("Author", self.fAuthor), ("Category", self.fCategory),
                        ("Year", self.fYear), ("Price ($)", self.fPrice), ("Description", self.fDesc),
                        ("Cover", self.fCover), ("Text", self.fText)]:
            form.addRow(name, w)
        form.addRow("", save)
        tabs.addTab(add, "Add book")

        taboo = QWidget()
        tl = QVBoxLayout(taboo)
        self.tabooList = QListWidget()
        tl.addWidget(self.tabooList, 1)
        row = QHBoxLayout()
        self.tabooInput = QLineEdit()
        self.tabooInput.setPlaceholderText("New taboo word")
        self.tabooInput.returnPressed.connect(self.addTaboo)
        a = QPushButton("Add")
        a.clicked.connect(self.addTaboo)
        r = secondary(QPushButton("Remove selected"))
        r.clicked.connect(self.removeTaboo)
        row.addWidget(self.tabooInput, 1)
        row.addWidget(a)
        row.addWidget(r)
        tl.addLayout(row)
        tabs.addTab(taboo, "Taboo words")

        acc = QWidget()
        al = QVBoxLayout(acc)
        self.users = makeTable(["Username", "Type", "Status", "Balance", "Purchases", "Spent", "Warnings"], 0)
        self.users.horizontalHeader().setMaximumSectionSize(520)
        al.addWidget(self.users, 1)
        row = QHBoxLayout()
        self.deposit = QDoubleSpinBox()
        self.deposit.setRange(0.01, 10000)
        self.deposit.setValue(10)
        self.deposit.setPrefix("$ ")
        reopen = QPushButton("Deposit and reopen selected account")
        reopen.clicked.connect(self.reopen)
        row.addWidget(self.deposit)
        row.addWidget(reopen)
        row.addStretch()
        al.addLayout(row)
        tabs.addTab(acc, "Accounts")

        funds = QWidget()
        fl = QVBoxLayout(funds)
        self.fundTable = makeTable(["Request", "Customer", "Amount", "Date"], 1)
        fl.addWidget(self.fundTable, 1)
        frow = QHBoxLayout()
        approve = QPushButton("Approve selected")
        approve.clicked.connect(lambda: self.decideFunds(True))
        reject = secondary(QPushButton("Reject selected"))
        reject.clicked.connect(lambda: self.decideFunds(False))
        frow.addWidget(approve)
        frow.addWidget(reject)
        frow.addStretch()
        fl.addLayout(frow)
        tabs.addTab(funds, "Fund requests")

        lists = QWidget()
        ll = QHBoxLayout(lists)
        self.noOrder, self.toOrder = QListWidget(), QListWidget()
        v1, v2 = QVBoxLayout(), QVBoxLayout()
        v1.addWidget(label("No-order list (more than 3 ratings, average below 2)", "h2"))
        v1.addWidget(self.noOrder)
        v2.addWidget(label("To-order list (more than 3 ratings, average above 4)", "h2"))
        v2.addWidget(self.toOrder)
        ll.addLayout(v1)
        ll.addLayout(v2)
        tabs.addTab(lists, "Book lists")

        fin = QWidget()
        fl = QVBoxLayout(fin)
        self.report = QTextBrowser()
        fl.addWidget(self.report)
        tabs.addTab(fin, "Finance")

    def refresh(self):
        guard(self, self._refresh)

    def _refresh(self):
        cur = self.fCategory.currentText()
        self.fCategory.clear()
        self.fCategory.addItems(self.c.catalog.categories())
        self.fCategory.setEditText(cur)
        self.tabooList.clear()
        self.tabooList.addItems(self.c.tabooWords())
        cust = self.c.customers()
        fillTable(self.users, [[u.username, u.type, u.status, money(u.balance()), u.purchaseCount,
                                money(u.totalSpent), u.warningCount] for u in cust], [u.userId for u in cust])
        reqs = self.c.fundRequests()
        fillTable(self.fundTable, [[r["requestId"], r["username"], money(r["amount"]), r["date"]] for r in reqs],
                  [r["requestId"] for r in reqs])
        no, to = self.c.bookLists()
        self.noOrder.clear()
        self.noOrder.addItems([f"{b.title} ({b.avgRating:.1f}, {b.ratingCount} ratings)" for b in no])
        self.toOrder.clear()
        self.toOrder.addItems([f"{b.title} ({b.avgRating:.1f}, {b.ratingCount} ratings)" for b in to])
        self.report.setPlainText(self.c.financeReport())

    def pickCover(self):
        p, _ = QFileDialog.getOpenFileName(self, "Cover image", "", "Images (*.png *.jpg *.jpeg *.jfif *.bmp *.webp *.tif *.tiff)")
        if p:
            self.coverPath = p
            self.fCover.setText(p.split("/")[-1])

    def pickText(self):
        p, _ = QFileDialog.getOpenFileName(self, "Book text", "", "Text (*.txt)")
        if p:
            self.textPath = p
            self.fText.setText(p.split("/")[-1])

    def addBook(self):
        def go():
            self.c.addBook(title=self.fTitle.text(), author=self.fAuthor.text(), category=self.fCategory.currentText(),
                           year=self.fYear.text(), price=self.fPrice.text(), cover=self.coverPath or None,
                           text=self.textPath or None, description=self.fDesc.toPlainText())
            for w in (self.fTitle, self.fAuthor, self.fYear, self.fPrice):
                w.clear()
            self.fDesc.clear()
            self.coverPath = self.textPath = ""
            self.fCover.setText("Choose cover image (optional)...")
            self.fText.setText("Choose book text file (optional)...")
            QMessageBox.information(self, "Smart Bookstore", "Book added.")
            self._refresh()

        guard(self, go)

    def addTaboo(self):
        def go():
            self.c.addTaboo(self.tabooInput.text())
            self.tabooInput.clear()
            self._refresh()

        guard(self, go)

    def removeTaboo(self):
        item = self.tabooList.currentItem()
        if item:
            guard(self, lambda: (self.c.removeTaboo(item.text()), self._refresh()))

    def decideFunds(self, approve):
        rid = selectedId(self.fundTable)
        if rid is None:
            QMessageBox.information(self, "Smart Bookstore", "Select a request first.")
            return

        def go():
            if approve:
                self.c.approveFunds(rid)
                QMessageBox.information(self, "Smart Bookstore", "Request approved and funds added.")
            else:
                self.c.rejectFunds(rid)
                QMessageBox.information(self, "Smart Bookstore", "Request rejected.")
            self._refresh()

        guard(self, go)

    def reopen(self):
        uid = selectedId(self.users)
        if uid is None:
            QMessageBox.information(self, "Smart Bookstore", "Select a customer first.")
            return

        def go():
            self.c.reopen(uid, self.deposit.value())
            QMessageBox.information(self, "Smart Bookstore", "Account reopened.")
            self._refresh()

        guard(self, go)


class MainWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self.setWindowTitle("Smart Bookstore")
        self.resize(1180, 760)
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        promo = label("Smart picks, a store assistant and mood-based recommendations, powered by a free local AI", "promo")
        promo.setAlignment(Qt.AlignCenter)
        root.addWidget(promo)
        nav = QFrame()
        nav.setObjectName("nav")
        nl = QHBoxLayout(nav)
        nl.setContentsMargins(12, 4, 12, 4)
        title = label("Smart Bookstore", "brand")
        nl.addWidget(title)
        self.buttons = {}
        for key, text in [("home", "Home"), ("browse", "Browse"), ("cart", "Cart"), ("account", "Account"),
                          ("admin", "Admin")]:
            b = QPushButton(text)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.buttons[key] = b
            nl.addWidget(b)
        nl.addStretch()
        self.who = label("")
        nl.addWidget(self.who)
        self.auth = QPushButton("Sign in")
        self.auth.clicked.connect(self.toggleAuth)
        nl.addWidget(self.auth)
        root.addWidget(nav)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages = {"login": LoginPage(self), "home": HomePage(self), "browse": BrowsePage(self),
                      "book": BookPage(self), "cart": CartPage(self), "account": AccountPage(self),
                      "admin": AdminPage(self)}
        for p in self.pages.values():
            self.stack.addWidget(p)
        self.needs = {"cart": "cart", "account": "account", "admin": "admin"}
        self.current = "home"
        self.go("login" if self.c.needsSetup() else "home")

    def updateNav(self):
        u = self.c.user
        for key, feature in self.needs.items():
            self.buttons[key].setVisible(u.canAccess(feature))
        n = sum(q for _, q in self.c.session.cart.items.values())
        self.buttons["cart"].setText(f"Cart ({n})" if n else "Cart")
        for key, b in self.buttons.items():
            b.setChecked(key == self.current)
        if u.userId == 0:
            self.who.setText("Visitor")
            self.auth.setText("Sign in")
        else:
            extra = f" · {money(u.balance())}" if u.account else ""
            self.who.setText(f"{u.username} ({u.type}){extra}")
            self.auth.setText("Sign out")

    def go(self, name):
        feature = self.needs.get(name)
        if feature and not self.c.user.canAccess(feature):
            name = "login" if self.c.user.userId == 0 else "home"
        if self.current == "login" and name != "login":
            self.pages["login"].leave()
        self.current = name
        self.stack.setCurrentWidget(self.pages[name])
        self.updateNav()
        self.pages[name].refresh()
        self.updateNav()

    def openQuote(self):
        if not self.c.user.canAccess("read"):
            QMessageBox.information(self, "Smart Bookstore",
                                    "Sign in to search by quote. You can read the books you buy.")
            return
        QuoteDialog(self).exec()

    def openBook(self, bookId):
        page = self.pages["book"]
        if guard(self, lambda: page.load(bookId)) is None:
            return
        self.current = "book"
        self.stack.setCurrentWidget(page)
        self.pages["login"].leave()
        self.updateNav()

    def afterLogin(self, user):
        self.pages["login"].leave()
        self.go("home")
        QMessageBox.information(self, "Smart Bookstore", f"Welcome, {user.username}!")

    def toggleAuth(self):
        if self.c.user.userId == 0:
            self.go("login")
        else:
            self.c.logout()
            self.go("home")

    def closeEvent(self, event):
        self.pages["login"].leave()
        super().closeEvent(event)


def lightPalette():
    p = QPalette()
    roles = {
        QPalette.Window: "#faf8f4", QPalette.WindowText: "#1b1b1b", QPalette.Base: "#ffffff",
        QPalette.AlternateBase: "#fbf9f5", QPalette.Text: "#1b1b1b", QPalette.Button: "#efeae0",
        QPalette.ButtonText: "#1b1b1b", QPalette.Highlight: "#247a67", QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: "#1c5d4f", QPalette.ToolTipText: "#ffffff", QPalette.PlaceholderText: "#7b8599",
        QPalette.Link: "#1c5d4f",
    }
    for role, code in roles.items():
        p.setColor(role, QColor(code))
    return p


def applyTheme(app):
    app.setStyle("Fusion")
    app.setPalette(lightPalette())
    app.setStyleSheet(STYLE)


def main():
    from . import seed
    from .controller import SystemController
    seed.seedIfEmpty()
    app = QApplication(sys.argv)
    applyTheme(app)
    controller = SystemController()
    win = MainWindow(controller)
    win.show()
    if controller.needsSetup():
        QMessageBox.information(win, "Smart Bookstore",
                                "Welcome! There is no super user yet.\nClick 'Create super user' to set up the store owner's face and/or voice login.")
    sys.exit(app.exec())
