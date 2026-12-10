import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from smartbookstore import config, face


def pattern(seed):
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 255, (12, 12), dtype=np.uint8)
    img = cv2.resize(base, (96, 96), interpolation=cv2.INTER_CUBIC)
    return cv2.equalizeHist(cv2.GaussianBlur(img, (0, 0), 2))


def fresh(backend="yolo"):
    config.set_data_dir(tempfile.mkdtemp(prefix="bsface_"))
    return face.FaceRecognizer(backend)


class YoloFace(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(3)
        self.epochs = config.YOLO_EPOCHS
        config.YOLO_EPOCHS = 12

    def tearDown(self):
        config.YOLO_EPOCHS = self.epochs

    @unittest.skipUnless(face.yoloAvailable(), "ultralytics not installed")
    def test_yolo_trains_recognizes_and_rejects_strangers(self):
        rec = fresh("yolo")
        self.assertEqual(rec.backend, "yolo")
        a, b, stranger = pattern(1), pattern(2), pattern(99)
        self.assertTrue(rec.trainCrops(face.augment(a, self.rng, 12), 1))
        self.assertTrue(rec.trainCrops(face.augment(b, self.rng, 12), 2))
        self.assertTrue(rec.useYolo(), rec.lastError)
        ok = rec.minConfidence()
        ra = rec.classifyCrop(face.augment(a, self.rng, 1)[0])
        rb = rec.classifyCrop(face.augment(b, self.rng, 1)[0])
        self.assertEqual(ra[0], 1)
        self.assertGreaterEqual(ra[1], ok)
        self.assertEqual(rb[0], 2)
        self.assertGreaterEqual(rb[1], ok)
        rs = rec.classifyCrop(stranger)
        self.assertTrue(rs is None or rs[1] < ok)
        again = face.FaceRecognizer("yolo")
        self.assertTrue(again.useYolo())
        self.assertEqual(again.classifyCrop(a)[0], 1)

    def test_falls_back_to_lbph_when_ultralytics_missing(self):
        with mock.patch.object(face, "yoloAvailable", return_value=False):
            rec = fresh("yolo")
        self.assertEqual(rec.backend, "lbph")
        a = pattern(5)
        self.assertTrue(rec.trainCrops(face.augment(a, self.rng, 12), 7))
        self.assertEqual(rec.classifyCrop(a)[0], 7)

    def test_yolo_training_error_keeps_login_working_with_lbph(self):
        rec = fresh("yolo")
        a = pattern(6)
        with mock.patch.object(face.FaceRecognizer, "_trainYolo", side_effect=RuntimeError("no weights")):
            self.assertTrue(rec.trainCrops(face.augment(a, self.rng, 12), 4))
        self.assertFalse(rec.useYolo())
        self.assertIn("no weights", rec.lastError)
        self.assertEqual(rec.classifyCrop(a)[0], 4)
        self.assertEqual(rec.minConfidence(), rec.lbphMin())

    def test_too_few_crops_rejected(self):
        rec = fresh("lbph")
        self.assertFalse(rec.trainCrops([pattern(1)] * 3, 1))


if __name__ == "__main__":
    unittest.main()
