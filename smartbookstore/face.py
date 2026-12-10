import sys
import shutil
from pathlib import Path
import cv2
import numpy as np
from . import config


def yoloAvailable():
    try:
        import ultralytics
        return True
    except Exception:
        return False


def augment(crop, rng, n):
    h, w = crop.shape[:2]
    out = []
    for _ in range(n):
        img = crop
        if rng.random() < 0.5:
            img = cv2.flip(img, 1)
        angle = rng.uniform(-9, 9)
        scale = rng.uniform(0.92, 1.08)
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
        m[:, 2] += rng.uniform(-5, 5, 2)
        img = cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REPLICATE)
        img = cv2.convertScaleAbs(img, alpha=rng.uniform(0.8, 1.2), beta=rng.uniform(-18, 18))
        if rng.random() < 0.3:
            img = cv2.GaussianBlur(img, (3, 3), 0)
        out.append(img)
    return out


def unknownSamples(count, size, rng):
    out = []
    for i in range(count):
        kind = i % 3
        noise = rng.integers(0, 255, (size, size), dtype=np.uint8)
        if kind == 1:
            noise = cv2.GaussianBlur(noise, (0, 0), rng.uniform(4, 12))
            noise = cv2.normalize(noise, None, 0, 255, cv2.NORM_MINMAX)
        elif kind == 2:
            x = np.linspace(0, 255, size, dtype=np.float32)
            grad = np.tile(x, (size, 1)) if rng.random() < 0.5 else np.tile(x[:, None], (1, size))
            noise = np.clip(grad + rng.normal(0, 25, (size, size)), 0, 255).astype(np.uint8)
        out.append(noise)
    return out


class FaceRecognizer:
    def __init__(self, backend=None):
        self.backend = backend or config.FACE_BACKEND
        if self.backend == "yolo" and not yoloAvailable():
            print("ultralytics is not installed, using the LBPH face recognizer instead.", file=sys.stderr)
            self.backend = "lbph"
        self.detector = cv2.CascadeClassifier(str(config.ASSETS / "haarcascade_frontalface_default.xml"))
        self.lbph = None
        self.yolo = None
        self.lastError = ""
        self.loadModel()

    def faceDir(self):
        return config.DATA / "faces"

    def lbphPath(self):
        return config.DATA / "models" / "face_lbph.yml"

    def yoloDir(self):
        return config.DATA / "models" / "face_yolo"

    def modelPath(self):
        return self.yoloDir() if self.backend == "yolo" else self.lbphPath()

    def useYolo(self):
        return self.backend == "yolo" and self.yolo is not None

    def detectFace(self, image):
        if image is None:
            return None
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
            gray = np.ascontiguousarray(gray, dtype=np.uint8)
            scale = 1.0
            small = gray
            if max(gray.shape[:2]) > 800:
                scale = 800.0 / max(gray.shape[:2])
                small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            boxes = self.detector.detectMultiScale(small, 1.1, 5, minSize=(60, 60))
        except cv2.error as e:
            print("face detector error:", str(e)[:160], file=sys.stderr)
            return None
        if len(boxes) == 0:
            return None
        x, y, w, h = (int(v / scale) for v in max(boxes, key=lambda b: b[2] * b[3]))
        crop = gray[y:y + h, x:x + w]
        if crop.size == 0:
            return None
        crop = cv2.resize(crop, (config.FACE_SIZE, config.FACE_SIZE))
        return cv2.equalizeHist(crop)

    def train(self, images, userId):
        crops = []
        for img in images:
            c = self.detectFace(img)
            if c is not None:
                crops.append(c)
        return self.trainCrops(crops, userId)

    def trainCrops(self, crops, userId):
        if len(crops) < config.MIN_FACE_CROPS:
            return False
        d = self.faceDir() / str(userId)
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        for i, c in enumerate(crops):
            cv2.imwrite(str(d / f"{i:03d}.png"), c)
        self.retrainAll()
        return True

    def deleteUser(self, userId):
        d = self.faceDir() / str(userId)
        if d.exists():
            shutil.rmtree(d)
        self.retrainAll()

    def _dataset(self):
        images, labels = [], []
        if not self.faceDir().exists():
            return images, labels
        for d in sorted(self.faceDir().iterdir()):
            if not d.is_dir() or not d.name.isdigit():
                continue
            for f in sorted(d.glob("*.png")):
                img = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    images.append(img)
                    labels.append(int(d.name))
        return images, labels

    def retrainAll(self):
        images, labels = self._dataset()
        if not images:
            self.lbph = None
            self.yolo = None
            if self.lbphPath().is_file():
                self.lbphPath().unlink()
            if self.yoloDir().is_dir():
                shutil.rmtree(self.yoloDir())
            return
        self._trainLbph(images, labels)
        if self.backend == "yolo":
            try:
                self._trainYolo(images, labels)
                self.lastError = ""
            except Exception as e:
                self.yolo = None
                self.lastError = str(e)
                print("YOLO training failed, using LBPH only:", str(e)[:200], file=sys.stderr)

    def _trainLbph(self, images, labels):
        rec = cv2.face.LBPHFaceRecognizer_create(radius=2, neighbors=8, grid_x=8, grid_y=8)
        rec.train(images, np.array(labels, dtype=np.int32))
        self.lbphPath().parent.mkdir(parents=True, exist_ok=True)
        rec.write(str(self.lbphPath()))
        self.lbph = rec

    def baseWeights(self):
        bundled = config.ASSETS / "yolov8n-cls.pt"
        if bundled.is_file():
            return str(bundled)
        cached = config.DATA / "models" / "yolov8n-cls.pt"
        if cached.is_file():
            return str(cached)
        from ultralytics import YOLO
        model = YOLO("yolov8n-cls.pt")
        src = getattr(model, "ckpt_path", None)
        if src and Path(src).is_file():
            cached.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, cached)
            return str(cached)
        return "yolov8n-cls.pt"

    def _trainYolo(self, images, labels):
        from ultralytics import YOLO
        root = config.DATA / "models" / "face_ds"
        if root.exists():
            shutil.rmtree(root)
        rng = np.random.default_rng(0)
        counts = {"train": 4, "val": 2}
        for split, extra in counts.items():
            for img, lab in zip(images, labels):
                d = root / split / str(lab)
                d.mkdir(parents=True, exist_ok=True)
                variants = ([img] if split == "train" else []) + augment(img, rng, extra)
                for v in variants:
                    cv2.imwrite(str(d / f"{len(list(d.glob('*.png'))):04d}.png"), v)
            d = root / split / "unknown"
            d.mkdir(parents=True, exist_ok=True)
            for i, v in enumerate(unknownSamples(max(30, len(images) * 2), config.FACE_SIZE, rng)):
                cv2.imwrite(str(d / f"{i:04d}.png"), v)
        out = self.yoloDir()
        out.mkdir(parents=True, exist_ok=True)
        model = YOLO(self.baseWeights())
        model.train(data=str(root), epochs=config.YOLO_EPOCHS, imgsz=64, batch=16, project=str(out), name="run",
                    exist_ok=True, verbose=False, plots=False, workers=0, device="cpu", seed=0, degrees=5.0,
                    fliplr=0.5)
        best = out / "run" / "weights" / "best.pt"
        shutil.copy(best, out / "best.pt")
        shutil.rmtree(root, ignore_errors=True)
        self.yolo = YOLO(str(out / "best.pt"))

    def loadModel(self):
        self.lbph = None
        self.yolo = None
        try:
            if self.lbphPath().exists():
                rec = cv2.face.LBPHFaceRecognizer_create()
                rec.read(str(self.lbphPath()))
                self.lbph = rec
        except Exception:
            self.lbph = None
        try:
            w = self.yoloDir() / "best.pt"
            if self.backend == "yolo" and w.exists():
                from ultralytics import YOLO
                self.yolo = YOLO(str(w))
        except Exception:
            self.yolo = None

    def classify(self, image):
        return self.classifyCrop(self.detectFace(image))

    def lbphResult(self, crop):
        if self.lbph is None:
            return None
        label, dist = self.lbph.predict(crop)
        return int(label), max(0.0, 1.0 - dist / config.FACE_DIST_SCALE)

    def classifyCrop(self, crop):
        if crop is None:
            return None
        lb = self.lbphResult(crop)
        if not self.useYolo():
            return lb
        res = self.yolo.predict(cv2.cvtColor(crop, cv2.COLOR_GRAY2BGR), imgsz=64, verbose=False)[0]
        name = res.names[int(res.probs.top1)]
        if not name.isdigit():
            return (0, 0.0)
        uid = int(name)
        if lb is None or lb[0] != uid or lb[1] < config.YOLO_LBPH_GATE:
            return (0, 0.0)
        return (uid, float(res.probs.top1conf))

    def lbphMin(self):
        return 1.0 - config.FACE_MAX_DISTANCE / config.FACE_DIST_SCALE

    def minConfidence(self):
        return config.YOLO_MIN_CONFIDENCE if self.useYolo() else self.lbphMin()
