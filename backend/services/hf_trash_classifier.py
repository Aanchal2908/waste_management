"""
Hugging Face Trash Classifier Service (ResNet-50)
Model: dvk65/trash-classifier-resnet50
Hugging Face: https://huggingface.co/dvk65/trash-classifier-resnet50

This service provides end-to-end integration for the dvk65/trash-classifier-resnet50
model, fine-tuned on the 13 college trash categories from dvk65/TrashTypes.

Supports:
1. Official Hugging Face Inference API / Router (or dedicated Inference Endpoint).
2. Optional local Keras / TensorFlow inference if model file is loaded locally.
3. Preprocessing, error handling (401, 503 loading, 429 rate limit, timeouts).
4. Output normalization into EcoSort waste categorization schema.
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional, Tuple

import cv2
import numpy as np
import requests

logger = logging.getLogger(__name__)

# Default Hugging Face Model Identifier
DEFAULT_HF_MODEL = "dvk65/trash-classifier-resnet50"
HF_ROUTER_BASE = "https://router.huggingface.co/hf-inference/models"

# 13 Target Class Names in exact dataset order (indices 0 to 12)
TARGET_CLASSES: List[str] = [
    "apples",
    "bananas",
    "bottles",
    "cans",
    "cardboard",
    "cups",
    "eggshells",
    "generalcompost",
    "mixers",
    "peels",
    "plasticbags",
    "plastics",
    "tissues",
]

# Domain taxonomy & disposal rules mapping for each class
CLASS_METADATA: Dict[str, Dict[str, Any]] = {
    "apples": {
        "display_name": "Apple / Fruit Scrap",
        "legacy_category": "Organic",
        "waste_category": "WET_WASTE",
        "recommended_bin": "GREEN_BIN",
        "bin_label": "ORGANIC / WET WASTE",
        "points": 5,
        "emoji": "🍎",
        "action": "Place fruit leftovers into the green organic/wet waste bin for composting.",
        "response": (
            "That looks like fruit food waste (apple). "
            "Place it directly into your green organic or wet waste bin."
        ),
        "warning": False,
    },
    "bananas": {
        "display_name": "Banana / Banana Peel",
        "legacy_category": "Organic",
        "waste_category": "WET_WASTE",
        "recommended_bin": "GREEN_BIN",
        "bin_label": "ORGANIC / WET WASTE",
        "points": 5,
        "emoji": "🍌",
        "action": "Banana peels are organic compostable waste. Place them into the green wet waste bin.",
        "response": (
            "That is an organic banana peel. "
            "Separate it from any plastic packaging and send it to compost or the green bin."
        ),
        "warning": False,
    },
    "bottles": {
        "display_name": "Plastic Bottle",
        "legacy_category": "Plastic",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "emoji": "🧴",
        "action": "Empty any remaining liquid, rinse lightly, crush, and place in the blue recyclable dry waste bin.",
        "response": (
            "That looks like a plastic bottle. "
            "Empty and rinse it, then place it in the blue recyclable waste bin."
        ),
        "warning": False,
    },
    "cans": {
        "display_name": "Metal / Aluminium Can",
        "legacy_category": "Metal",
        "waste_category": "RECYCLABLE_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "RECYCLABLE / METAL",
        "points": 10,
        "emoji": "🥫",
        "action": "Empty contents, give it a quick rinse, and place with recyclable metal in the blue bin.",
        "response": (
            "That looks like a recyclable aluminium or metal can. "
            "Empty and rinse it before placing it in the blue bin."
        ),
        "warning": False,
    },
    "cardboard": {
        "display_name": "Cardboard Box / Packaging",
        "legacy_category": "Paper",
        "waste_category": "RECYCLABLE_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "PAPER / DRY WASTE",
        "points": 5,
        "emoji": "📦",
        "action": "Flatten the cardboard, keep it clean and dry, and place it in the blue paper recycling bin.",
        "response": (
            "That looks like cardboard packaging. "
            "Flatten it, ensure it stays dry, and place it in the blue recycling bin."
        ),
        "warning": False,
    },
    "cups": {
        "display_name": "Disposable Cup",
        "legacy_category": "Plastic",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "emoji": "🥤",
        "action": "Empty any residual liquid, discard straws/lids separately, and place in the dry waste bin.",
        "response": (
            "That looks like a disposable cup. "
            "Empty any liquid completely and place it in dry waste."
        ),
        "warning": False,
    },
    "eggshells": {
        "display_name": "Eggshells",
        "legacy_category": "Organic",
        "waste_category": "WET_WASTE",
        "recommended_bin": "GREEN_BIN",
        "bin_label": "ORGANIC / WET WASTE",
        "points": 5,
        "emoji": "🥚",
        "action": "Eggshells are rich in minerals for compost. Place them into your green wet waste bin.",
        "response": (
            "Eggshells are great for compost. "
            "Place them directly into your green organic or wet waste bin."
        ),
        "warning": False,
    },
    "generalcompost": {
        "display_name": "Leftover Food / General Compost",
        "legacy_category": "Organic",
        "waste_category": "WET_WASTE",
        "recommended_bin": "GREEN_BIN",
        "bin_label": "ORGANIC / WET WASTE",
        "points": 5,
        "emoji": "🥗",
        "action": "Separate from any non-biodegradable packaging and place in the green wet waste bin.",
        "response": (
            "That is organic food waste. "
            "Separate it from any packaging and place it in the green organic bin."
        ),
        "warning": False,
    },
    "mixers": {
        "display_name": "Wooden Coffee Stirrer / Mixer",
        "legacy_category": "Organic",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "DRY WASTE / COMPOST",
        "points": 5,
        "emoji": "🥢",
        "action": "Clean wooden stirrers can be composted or placed with dry waste according to local guidelines.",
        "response": (
            "That looks like a wooden beverage stirrer. "
            "Place it with dry waste or local compost collection."
        ),
        "warning": False,
    },
    "peels": {
        "display_name": "Orange / Citrus Peel",
        "legacy_category": "Organic",
        "waste_category": "WET_WASTE",
        "recommended_bin": "GREEN_BIN",
        "bin_label": "ORGANIC / WET WASTE",
        "points": 5,
        "emoji": "🍊",
        "action": "Citrus peels are organic waste. Place them into the green wet waste or compost bin.",
        "response": (
            "That looks like fruit peel waste. "
            "Place it in the green organic or wet waste bin."
        ),
        "warning": False,
    },
    "plasticbags": {
        "display_name": "Plastic Bag",
        "legacy_category": "Plastic",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "emoji": "🛍️",
        "action": "Make sure the plastic bag is empty and dry. Place it in dry waste or your local soft plastics drop-off.",
        "response": (
            "That is a plastic bag. "
            "Ensure it is clean and dry, then place it in recyclable dry waste."
        ),
        "warning": False,
    },
    "plastics": {
        "display_name": "Plastic Wrapper / Packaging",
        "legacy_category": "Plastic",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "emoji": "🍫",
        "action": "Ensure it is free of food residue and dispose of it with dry recyclable waste in the blue bin.",
        "response": (
            "That looks like plastic wrapping or packaging. "
            "Empty any food residue and place it in the blue dry waste bin."
        ),
        "warning": False,
    },
    "tissues": {
        "display_name": "Tissue Paper / Napkin",
        "legacy_category": "Paper",
        "waste_category": "DRY_WASTE",
        "recommended_bin": "BLUE_BIN",
        "bin_label": "PAPER / DRY WASTE",
        "points": 5,
        "emoji": "🧻",
        "action": "Dry tissue paper and napkins can be placed in dry waste. Soiled tissues should follow municipal sanitary guidelines.",
        "response": (
            "That is tissue paper. "
            "Place clean paper in dry waste, or follow local sanitary guidelines if soiled."
        ),
        "warning": False,
    },
}


class HuggingFaceInferenceError(Exception):
    """Base exception for Hugging Face inference errors."""

    def __init__(self, message: str, status_code: int = 500, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class HuggingFaceAuthError(HuggingFaceInferenceError):
    """Raised when Hugging Face API key is missing or invalid (HTTP 401)."""

    def __init__(self, message: str = "Hugging Face API key is missing or unauthorized."):
        super().__init__(
            message=message,
            status_code=401,
            details={
                "hint": "Set HUGGINGFACE_API_KEY in your backend/.env file with a valid token from https://huggingface.co/settings/tokens"
            },
        )


class HuggingFacePermissionError(HuggingFaceInferenceError):
    """Raised when Hugging Face token lacks inference provider permissions (HTTP 403)."""

    def __init__(
        self,
        message: str = "Hugging Face token does not have permission to call Inference Providers."
    ):
        super().__init__(
            message=message,
            status_code=403,
            details={
                "hint": (
                    "Your Hugging Face token was created without the 'Make calls to Inference Providers' permission. "
                    "Go to https://huggingface.co/settings/tokens, create or edit your token, check 'Make calls to Inference Providers' "
                    "(under Inference permissions, or create a classic 'Read' token), then update HUGGINGFACE_API_KEY in backend/.env."
                )
            },
        )


class HuggingFaceModelLoadingError(HuggingFaceInferenceError):
    """Raised when Hugging Face model is currently loading/warming up (HTTP 503)."""

    def __init__(self, estimated_time: Optional[float] = None):
        msg = "Hugging Face model dvk65/trash-classifier-resnet50 is currently loading."
        if estimated_time:
            msg += f" Estimated warm-up time: {estimated_time:.1f} seconds. Please retry shortly."
        super().__init__(
            message=msg,
            status_code=503,
            details={"estimated_time": estimated_time, "is_loading": True},
        )


class HuggingFaceRateLimitError(HuggingFaceInferenceError):
    """Raised when Hugging Face rate limit is reached (HTTP 429)."""

    def __init__(self, message: str = "Hugging Face rate limit reached. Please wait before retrying."):
        super().__init__(message=message, status_code=429)


class HuggingFaceTrashClassifier:
    """Production service for dvk65/trash-classifier-resnet50."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        local_model_path: Optional[str] = None,
        timeout: int = 35,
    ):
        self.api_key = api_key or os.getenv("HUGGINGFACE_API_KEY") or os.getenv("HF_TOKEN")
        self.model_name = model_name or os.getenv("HUGGINGFACE_MODEL") or DEFAULT_HF_MODEL
        self.endpoint_url = endpoint_url or os.getenv("HUGGINGFACE_INFERENCE_ENDPOINT")
        self.space_url = os.getenv("HUGGINGFACE_SPACE_URL") or (
            self.endpoint_url if self.endpoint_url and (".hf.space" in self.endpoint_url or "7860" in self.endpoint_url) else None
        )
        self.local_model_path = local_model_path or os.getenv("HUGGINGFACE_LOCAL_MODEL_PATH")
        self.timeout = timeout
        self._local_model = None

        # Determine target API URL
        if self.endpoint_url:
            self.api_url = self.endpoint_url
        else:
            self.api_url = f"{HF_ROUTER_BASE}/{self.model_name}"

    @staticmethod
    def _has_tensorflow() -> bool:
        """Returns True if TensorFlow is installed and importable in this environment."""
        try:
            import tensorflow as tf  # pylint: disable=import-outside-toplevel # noqa: F401
            return True
        except Exception:
            return False

    def _get_space_url(self) -> Optional[str]:
        """Returns the active Hugging Face Space URL if configured or reachable locally."""
        if self.space_url:
            return self.space_url
        try:
            res = requests.get("http://127.0.0.1:7860/info", timeout=0.8)
            if res.status_code == 200:
                return "http://127.0.0.1:7860"
        except Exception:
            pass
        return None

    def is_configured(self) -> bool:
        """Returns True if the service has an API key or local model available."""
        return bool(self.api_key or self.local_model_path)

    def preprocess_image(
        self, image_bytes: bytes, max_dimension: int = 1600
    ) -> Tuple[bytes, np.ndarray, int, int]:
        """Validates and preprocesses image bytes using OpenCV.

        Returns:
            Tuple of (processed_jpeg_bytes, decoded_rgb_image, width, height)
        """
        if not image_bytes:
            raise ValueError("Image data is empty.")

        image_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
        decoded_bgr = cv2.imdecode(image_buffer, cv2.IMREAD_COLOR)

        if decoded_bgr is None or decoded_bgr.size == 0:
            raise ValueError("Could not decode the uploaded image. Please ensure it is a valid JPEG/PNG image.")

        height, width = decoded_bgr.shape[:2]
        if height <= 0 or width <= 0:
            raise ValueError("The uploaded image has invalid dimensions.")

        largest_dim = max(width, height)
        if largest_dim > max_dimension:
            scale = max_dimension / largest_dim
            new_w = round(width * scale)
            new_h = round(height * scale)
            resized = cv2.resize(decoded_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
        else:
            resized = decoded_bgr

        # Convert BGR to RGB for model array
        rgb_image = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        # Encode back to high-quality JPEG for API submission
        encoded_ok, jpeg_buf = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not encoded_ok:
            raise ValueError("Failed to encode processed image.")

        return jpeg_buf.tobytes(), rgb_image, width, height

    def _resolve_label(self, raw_label: Any) -> Tuple[str, Optional[int]]:
        """Maps any Hugging Face label output format to our standardized class name."""
        clean = str(raw_label).strip().lower()

        # Direct match with known classes
        if clean in CLASS_METADATA:
            return clean, TARGET_CLASSES.index(clean)

        # Match LABEL_0 .. LABEL_12 pattern commonly returned by Hugging Face
        if clean.startswith("label_") or clean.startswith("label "):
            suffix = clean.replace("label_", "").replace("label ", "").strip()
            if suffix.isdigit():
                idx = int(suffix)
                if 0 <= idx < len(TARGET_CLASSES):
                    matched = TARGET_CLASSES[idx]
                    return matched, idx

        # Partial matching fallback
        for known_class in TARGET_CLASSES:
            if known_class in clean or clean in known_class:
                return known_class, TARGET_CLASSES.index(known_class)

        # Unknown label
        return clean, None

    def _call_hf_inference_api(self, image_bytes: bytes) -> List[Dict[str, Any]]:
        """Executes inference via Hugging Face Inference API, Space, or Hub model."""
        if not self.api_key:
            raise HuggingFaceAuthError(
                "HUGGINGFACE_API_KEY is not configured in backend/.env. "
                "Please configure a Hugging Face user access token."
            )

        # 1. If Space is available (either configured or running locally), use it
        active_space = self._get_space_url()
        if active_space:
            try:
                return self._call_space_api(image_bytes, active_space)
            except Exception as space_err:
                logger.warning("Space API call to %s failed: %s, checking fallbacks...", active_space, space_err)

        # 2. If TensorFlow is available, use direct in-process inference with weights from Hugging Face Hub
        if self._has_tensorflow():
            try:
                img_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
                decoded_bgr = cv2.imdecode(img_buffer, cv2.IMREAD_COLOR)
                if decoded_bgr is not None:
                    rgb_img = cv2.cvtColor(decoded_bgr, cv2.COLOR_BGR2RGB)
                    return self._call_local_model(rgb_img)
            except Exception as tf_err:
                logger.warning("Local TensorFlow inference failed: %s, falling back to API...", tf_err)

        # 3. Standard Hugging Face Inference API / Router
        headers = {
            "Authorization": f"Bearer {self.api_key.strip()}",
            "Content-Type": "image/jpeg",
            "Accept": "application/json",
            "x-use-cache": "true",
            "x-wait-for-model": "true",
        }
        call_url = self.api_url
        post_kwargs = {"headers": headers, "data": image_bytes}

        try:
            logger.info("Calling Hugging Face Inference endpoint: %s", call_url)
            response = requests.post(
                call_url,
                timeout=(10.0, float(self.timeout)),
                **post_kwargs,
            )
        except requests.exceptions.Timeout:
            raise HuggingFaceInferenceError(
                f"Hugging Face Inference API timed out after {self.timeout}s.",
                status_code=504,
            )
        except requests.exceptions.ConnectionError as err:
            raise HuggingFaceInferenceError(
                f"Could not connect to Hugging Face Inference API: {err}",
                status_code=502,
            )
        except requests.exceptions.RequestException as err:
            raise HuggingFaceInferenceError(
                f"Request to Hugging Face failed: {err}",
                status_code=500,
            )

        status = response.status_code

        if status == 401:
            raise HuggingFaceAuthError(
                "Hugging Face authorization failed. Your HUGGINGFACE_API_KEY is invalid or expired."
            )

        if status == 403:
            error_msg = response.text
            try:
                err_json = response.json()
                if "error" in err_json:
                    error_msg = err_json["error"]
            except Exception:
                pass
            raise HuggingFacePermissionError(
                f"Hugging Face permission error (403): {error_msg}"
            )

        if status == 429:
            raise HuggingFaceRateLimitError()

        if status == 503:
            try:
                err_data = response.json()
                est_time = err_data.get("estimated_time")
            except Exception:
                est_time = None
            raise HuggingFaceModelLoadingError(estimated_time=est_time)

        if status == 400:
            error_msg = response.text
            try:
                err_json = response.json()
                if "error" in err_json:
                    error_msg = err_json["error"]
            except Exception:
                pass

            if "not supported by provider" in error_msg.lower():
                raise HuggingFaceInferenceError(
                    f"Model '{self.model_name}' is a Keras model that is not supported by Hugging Face's free shared serverless router (hf-inference). To run this specific model, deploy it to a Hugging Face Dedicated Inference Endpoint and set HUGGINGFACE_INFERENCE_ENDPOINT in backend/.env, or download trashclassify_13.keras for local execution.",
                    status_code=400,
                    details={
                        "is_unsupported_serverless": True,
                        "model": self.model_name,
                        "hint": "Deploy to Hugging Face Inference Endpoints or set HUGGINGFACE_LOCAL_MODEL_PATH.",
                    },
                )
            raise HuggingFaceInferenceError(
                f"Hugging Face Inference API error (400): {error_msg}",
                status_code=400,
            )

        try:
            predictions = response.json()
        except json.JSONDecodeError:
            raise HuggingFaceInferenceError(
                f"Hugging Face returned invalid non-JSON response: {response.text[:200]}",
                status_code=502,
            )

        # Format validation: list of classification items [{"label": ..., "score": ...}]
        if isinstance(predictions, dict):
            if "error" in predictions:
                raise HuggingFaceInferenceError(predictions["error"], status_code=500)
            if "data" in predictions and isinstance(predictions["data"], list):
                # Gradio Space API response: [conf_dict, markdown, structured_json]
                data_list = predictions["data"]
                if len(data_list) > 2 and isinstance(data_list[2], dict) and "top_predictions" in data_list[2]:
                    predictions = [
                        {"label": p.get("label", p.get("display")), "score": p.get("score", 0.0)}
                        for p in data_list[2]["top_predictions"]
                    ]
                elif len(data_list) > 0 and isinstance(data_list[0], dict):
                    predictions = [{"label": k, "score": v} for k, v in data_list[0].items()]
            elif "predictions" in predictions and isinstance(predictions["predictions"], list):
                predictions = predictions["predictions"]
            else:
                # If wrapped in single result
                predictions = [predictions]

        if not isinstance(predictions, list) or len(predictions) == 0:
            raise HuggingFaceInferenceError(
                "Hugging Face returned an unexpected response structure.",
                status_code=502,
                details={"raw_response": str(predictions)[:300]},
            )

        return predictions

    def _call_local_model(self, rgb_image: np.ndarray) -> List[Dict[str, Any]]:
        """Executes inference locally using TensorFlow/Keras with weights from Hugging Face Hub."""
        try:
            import tensorflow as tf  # pylint: disable=import-outside-toplevel
        except ImportError:
            raise HuggingFaceInferenceError(
                "TensorFlow is not installed in the local environment for local model execution.",
                status_code=500,
            )

        if self._local_model is None:
            model_path = self.local_model_path
            if not model_path or not os.path.exists(model_path):
                from huggingface_hub import hf_hub_download  # pylint: disable=import-outside-toplevel
                logger.info(
                    "Downloading/loading model '%s' from Hugging Face Hub...",
                    self.model_name
                )
                model_path = hf_hub_download(
                    repo_id=self.model_name,
                    filename="trashclassify_13.keras",
                )

            logger.info("Loading Keras model from %s...", model_path)
            RESNET_PREPROCESS = tf.keras.applications.resnet50.preprocess_input
            self._local_model = tf.keras.models.load_model(
                model_path,
                custom_objects={"preprocess_input": RESNET_PREPROCESS},
                safe_mode=False,
            )

        # Preprocess input (matches hf_space_demo/app.py exactly)
        from PIL import Image  # pylint: disable=import-outside-toplevel
        pil_img = Image.fromarray(rgb_image).convert("RGB").resize((224, 224))
        img_array = np.array(pil_img, dtype=np.float32)
        img_batch = np.expand_dims(img_array, axis=0)
        # Pass raw RGB [0, 255] tensor: the Keras model graph itself contains
        # Layer 1: Resizing(224, 224) and Layer 2: lambda_3 (preprocess_input).
        # Passing img_batch directly allows clean, single preprocessing without double-mean subtraction.
        preds = self._local_model.predict(img_batch, verbose=0)[0]
        result = []
        for idx, score in enumerate(preds):
            label_name = TARGET_CLASSES[idx] if idx < len(TARGET_CLASSES) else f"class_{idx}"
            result.append({"label": label_name, "score": float(score)})

        result.sort(key=lambda x: x["score"], reverse=True)
        return result

    def _call_space_api(self, image_bytes: bytes, space_url: str) -> List[Dict[str, Any]]:
        """Executes inference via the Hugging Face Space Gradio API."""
        base_url = space_url.rstrip("/")
        files = {"files": ("waste.jpg", image_bytes, "image/jpeg")}
        headers = {}
        if self.api_key and "hf.space" in base_url:
            headers["Authorization"] = f"Bearer {self.api_key.strip()}"

        try:
            up_res = requests.post(
                f"{base_url}/upload",
                files=files,
                headers=headers,
                timeout=(5.0, float(self.timeout)),
            )
            if up_res.status_code != 200:
                raise HuggingFaceInferenceError(
                    f"Failed to upload image to Hugging Face Space: {up_res.text}",
                    status_code=502,
                )
            uploaded_path = up_res.json()[0]
            pred_payload = {"data": [{"path": uploaded_path}]}
            pred_res = requests.post(
                f"{base_url}/api/predict",
                json=pred_payload,
                headers=headers,
                timeout=(5.0, float(self.timeout)),
            )
            if pred_res.status_code != 200:
                raise HuggingFaceInferenceError(
                    f"Hugging Face Space prediction failed: {pred_res.text}",
                    status_code=502,
                )
            data = pred_res.json().get("data", [])
            if len(data) > 2 and isinstance(data[2], dict) and "top_predictions" in data[2]:
                return [
                    {"label": p.get("label", p.get("display")), "score": float(p.get("score", 0.0))}
                    for p in data[2]["top_predictions"]
                ]
            elif len(data) > 0 and isinstance(data[0], dict):
                conf_obj = data[0]
                if "confidences" in conf_obj and isinstance(conf_obj["confidences"], list):
                    return [
                        {"label": c.get("label"), "score": float(c.get("confidence", 0.0))}
                        for c in conf_obj["confidences"]
                    ]
                return [{"label": k, "score": float(v)} for k, v in conf_obj.items()]
            else:
                raise HuggingFaceInferenceError("Unexpected response structure from Hugging Face Space.")
        except requests.exceptions.RequestException as err:
            raise HuggingFaceInferenceError(
                f"Could not connect to Hugging Face Space: {err}",
                status_code=502,
            )

    def classify_image(self, image_bytes: bytes) -> Dict[str, Any]:
        """Classifies an image using the Hugging Face model and normalizes the output.

        Args:
            image_bytes: Raw bytes of the uploaded image.

        Returns:
            Normalized dictionary containing classification, disposal instructions,
            confidence score, top-k predictions, and backward-compatible fields.
        """
        # 1. Preprocess image
        processed_bytes, rgb_image, width, height = self.preprocess_image(image_bytes)

        # 2. Execute inference across available backends
        if self.local_model_path and os.path.exists(self.local_model_path):
            raw_predictions = self._call_local_model(rgb_image)
            provider = "Hugging Face Model (ResNet-50 / dvk65)"
        else:
            raw_predictions = self._call_hf_inference_api(processed_bytes)
            if self.space_url or self._get_space_url():
                provider = "Hugging Face Space (dvk65/trash-classifier-resnet50)"
            elif self._has_tensorflow():
                provider = "Hugging Face Model (ResNet-50 / dvk65)"
            else:
                provider = "Hugging Face Inference"

        # 3. Parse and normalize predictions
        normalized_predictions = []
        for pred in raw_predictions:
            raw_lbl = pred.get("label", "")
            score = float(pred.get("score", 0.0))
            matched_class, class_idx = self._resolve_label(raw_lbl)
            meta = CLASS_METADATA.get(matched_class, {})

            normalized_predictions.append({
                "raw_label": str(raw_lbl),
                "resolved_class": matched_class,
                "display_name": meta.get("display_name", matched_class.capitalize()),
                "waste_category": meta.get("waste_category", "UNKNOWN"),
                "recommended_bin": meta.get("recommended_bin", "UNKNOWN"),
                "score": round(score, 4),
            })

        normalized_predictions.sort(key=lambda x: x["score"], reverse=True)

        if not normalized_predictions:
            raise HuggingFaceInferenceError(
                "Model returned no predictions.",
                status_code=502,
            )

        top_pred = normalized_predictions[0]
        top_class = top_pred["resolved_class"]
        confidence = top_pred["score"]

        # If top class is recognized, grab rich metadata
        if top_class in CLASS_METADATA:
            data = CLASS_METADATA[top_class]
            detected_item = data["display_name"]
            waste_category = data["waste_category"]
            recommended_bin = data["recommended_bin"]
            disposal_instruction = data["action"]
            legacy_category = data["legacy_category"]
            bin_name = data["bin_label"]
            points = data["points"]
            response_msg = data["response"]
            warning = data["warning"]
            emoji = data["emoji"]
        else:
            # Fallback for unrecognized class
            detected_item = str(top_class).capitalize()
            waste_category = "UNKNOWN"
            recommended_bin = "UNKNOWN"
            disposal_instruction = "Check local municipality guidelines for disposal of this item."
            legacy_category = "Unknown"
            bin_name = "UNKNOWN"
            points = 0
            response_msg = f"Detected {detected_item} with {round(confidence * 100)}% confidence."
            warning = False
            emoji = "♻️"

        # 4. Return normalized structured response
        return {
            "success": True,
            "detected_item": detected_item,
            "waste_category": waste_category,
            "recommended_bin": recommended_bin,
            "disposal_instruction": disposal_instruction,
            "confidence": confidence,
            # Top-3 predictions for transparent AI breakdown
            "top_predictions": normalized_predictions[:3],
            # Model metadata
            "model_info": {
                "name": self.model_name,
                "provider": provider,
                "architecture": "ResNet-50",
                "huggingface_url": f"https://huggingface.co/{self.model_name}",
            },
            # Backward-compatible fields for existing frontend
            "key": legacy_category,
            "item": detected_item,
            "category": legacy_category,
            "bin": bin_name,
            "points": points,
            "action": disposal_instruction,
            "response": response_msg,
            "warning": warning,
            "emoji": emoji,
            "image_dimensions": {"width": width, "height": height},
        }
