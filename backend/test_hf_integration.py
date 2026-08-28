"""
Automated Integration & Unit Tests
Hugging Face dvk65/trash-classifier-resnet50 Model Integration
"""

import os
import io
import unittest
import numpy as np
import cv2

from app import app
from services.hf_trash_classifier import (
    HuggingFaceTrashClassifier,
    HuggingFaceAuthError,
    HuggingFacePermissionError,
    HuggingFaceInferenceError,
    HuggingFaceModelLoadingError,
    HuggingFaceRateLimitError,
    TARGET_CLASSES,
    CLASS_METADATA,
    DEFAULT_HF_MODEL,
)


class TestHFLabelsAndTaxonomy(unittest.TestCase):
    """Verifies that all 13 target classes are properly mapped to EcoSort disposal taxonomy."""

    def test_target_classes_count(self):
        self.assertEqual(len(TARGET_CLASSES), 13)

    def test_all_classes_in_metadata(self):
        for class_name in TARGET_CLASSES:
            self.assertIn(
                class_name,
                CLASS_METADATA,
                f"Class '{class_name}' is missing from CLASS_METADATA mapping."
            )
            meta = CLASS_METADATA[class_name]
            self.assertIn("display_name", meta)
            self.assertIn("waste_category", meta)
            self.assertIn("recommended_bin", meta)
            self.assertIn("action", meta)
            self.assertIn("points", meta)
            self.assertIn("bin_label", meta)
            self.assertIn(meta["recommended_bin"], ["GREEN_BIN", "BLUE_BIN", "YELLOW_BIN", "RED_BIN"])
            self.assertIn(meta["waste_category"], ["WET_WASTE", "DRY_WASTE", "RECYCLABLE_WASTE", "E_WASTE"])

    def test_label_resolution(self):
        classifier = HuggingFaceTrashClassifier()

        # Direct name match
        matched, idx = classifier._resolve_label("bottles")
        self.assertEqual(matched, "bottles")
        self.assertEqual(idx, 2)

        # LABEL_N format returned by Hugging Face
        matched, idx = classifier._resolve_label("LABEL_4")
        self.assertEqual(matched, "cardboard")
        self.assertEqual(idx, 4)

        # Label with whitespace / uppercase
        matched, idx = classifier._resolve_label(" PLASTICS ")
        self.assertEqual(matched, "plastics")
        self.assertEqual(idx, 11)


class TestImagePreprocessing(unittest.TestCase):
    """Tests OpenCV image preprocessing and validation."""

    def setUp(self):
        self.classifier = HuggingFaceTrashClassifier()
        # Create a synthetic 100x100 RGB image
        self.test_img = np.zeros((100, 100, 3), dtype=np.uint8)
        self.test_img[:, :] = [100, 150, 200]
        _, encoded = cv2.imencode(".jpg", self.test_img)
        self.test_bytes = encoded.tobytes()

    def test_valid_image_preprocessing(self):
        jpeg_bytes, rgb_img, w, h = self.classifier.preprocess_image(self.test_bytes)
        self.assertIsInstance(jpeg_bytes, bytes)
        self.assertGreater(len(jpeg_bytes), 0)
        self.assertEqual(w, 100)
        self.assertEqual(h, 100)
        self.assertEqual(rgb_img.shape, (100, 100, 3))

    def test_empty_image_error(self):
        with self.assertRaises(ValueError):
            self.classifier.preprocess_image(b"")

    def test_corrupted_image_error(self):
        with self.assertRaises(ValueError):
            self.classifier.preprocess_image(b"not_a_valid_image_payload")

    def test_plastic_sample_image(self):
        sample_path = os.path.join(os.path.dirname(__file__), "plastic.jpg")
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                sample_bytes = f.read()
            jpeg_bytes, rgb_img, w, h = self.classifier.preprocess_image(sample_bytes)
            self.assertGreater(len(jpeg_bytes), 0)
            self.assertEqual(w, 381)
            self.assertEqual(h, 500)


class TestHFOutputNormalization(unittest.TestCase):
    """Tests normalization of raw predictions into the full EcoSort schema."""

    def test_normalization_structure(self):
        classifier = HuggingFaceTrashClassifier()
        mock_raw = [
            {"label": "bottles", "score": 0.885},
            {"label": "plastics", "score": 0.082},
            {"label": "cups", "score": 0.021},
        ]

        # Use mock call to test parsing layer directly
        classifier._call_hf_inference_api = lambda _: mock_raw

        # Create dummy image
        img = np.zeros((50, 50, 3), dtype=np.uint8)
        _, encoded = cv2.imencode(".jpg", img)

        res = classifier.classify_image(encoded.tobytes())

        # Schema checks
        self.assertTrue(res["success"])
        self.assertEqual(res["detected_item"], "Plastic Bottle")
        self.assertEqual(res["waste_category"], "DRY_WASTE")
        self.assertEqual(res["recommended_bin"], "BLUE_BIN")
        self.assertEqual(res["points"], 10)
        self.assertAlmostEqual(res["confidence"], 0.885, places=2)
        self.assertEqual(res["model_info"]["name"], DEFAULT_HF_MODEL)
        self.assertEqual(len(res["top_predictions"]), 3)
        self.assertEqual(res["top_predictions"][0]["resolved_class"], "bottles")
        self.assertIn("action", res)
        self.assertIn("response", res)
        self.assertIn("bin", res)
        self.assertIn("key", res)


class TestFlaskEndpoints(unittest.TestCase):
    """Tests the Flask endpoints."""

    def setUp(self):
        self.client = app.test_client()
        self.client.testing = True

    def test_home_endpoint(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn("detection_backend", data)
        self.assertIn("huggingface_model", data)

    def test_health_endpoint(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "healthy")
        self.assertIn("model", data)
        self.assertEqual(data["model"]["name"], DEFAULT_HF_MODEL)

    def test_detect_waste_missing_file(self):
        res = self.client.post("/detect-waste")
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertIn("error", data)

    def test_detect_waste_empty_file(self):
        res = self.client.post(
            "/detect-waste",
            data={"image": (io.BytesIO(b""), "empty.jpg")},
            content_type="multipart/form-data"
        )
        self.assertEqual(res.status_code, 400)

    def test_detect_waste_unauthenticated(self):
        # Temporarily ensure no key is present to verify safe 401 error response
        orig_key = app.view_functions["detect_waste"].__globals__["hf_classifier"].api_key
        app.view_functions["detect_waste"].__globals__["hf_classifier"].api_key = None

        sample_path = os.path.join(os.path.dirname(__file__), "plastic.jpg")
        with open(sample_path, "rb") as img:
            res = self.client.post(
                "/detect-waste",
                data={"image": (img, "plastic.jpg")},
                content_type="multipart/form-data"
            )

        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertIn("error", data)
        self.assertIn("Hugging Face API key is missing", data["error"])

        # Restore key
        app.view_functions["detect_waste"].__globals__["hf_classifier"].api_key = orig_key

    def test_detect_waste_permission_error(self):
        # Verify status 403 is returned when Hugging Face token lacks inference permission
        classifier = app.view_functions["detect_waste"].__globals__["hf_classifier"]
        orig_call = classifier._call_hf_inference_api

        def raise_permission_error(_):
            raise HuggingFacePermissionError("Hugging Face permission error (403): Token lacks permission")

        classifier._call_hf_inference_api = raise_permission_error

        sample_path = os.path.join(os.path.dirname(__file__), "plastic.jpg")
        with open(sample_path, "rb") as img:
            res = self.client.post(
                "/detect-waste",
                data={"image": (img, "plastic.jpg")},
                content_type="multipart/form-data"
            )

        self.assertEqual(res.status_code, 403)
        data = res.get_json()
        self.assertIn("error", data)
        self.assertIn("Hugging Face Permission Error (403)", data["error"])

        classifier._call_hf_inference_api = orig_call

    def test_chat_missing_body(self):
        # When GROQ_API_KEY is not configured or groq is unavailable, chat properly reports 500
        res = self.client.post("/chat", json={})
        groq_client = app.view_functions["chat"].__globals__.get("groq_client")
        if not os.getenv("GROQ_API_KEY") or groq_client is None:
            self.assertEqual(res.status_code, 500)
            data = res.get_json()
            self.assertIn("Groq API key is missing", data["error"])
        else:
            self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
