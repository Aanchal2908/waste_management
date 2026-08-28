"""
EcoSort AI - Backend Server
Flask application integrating:
1. Hugging Face ResNet-50 Vision Model: dvk65/trash-classifier-resnet50
2. EcoBin Conversational Assistant
"""

import os
import json
import base64
import logging
from typing import Dict, Any

import cv2
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

# Import Hugging Face Trash Classifier service
from services.hf_trash_classifier import (
    HuggingFaceTrashClassifier,
    HuggingFaceInferenceError,
    HuggingFaceAuthError,
    HuggingFacePermissionError,
    HuggingFaceModelLoadingError,
    HuggingFaceRateLimitError,
    DEFAULT_HF_MODEL,
)

# Optional Groq client import
try:
    from groq import APIError, APIConnectionError, APIStatusError, Groq, RateLimitError
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    Groq = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger("ecosort.backend")

# =========================================================
# LOAD ENVIRONMENT VARIABLES
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Hugging Face Settings
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY") or os.getenv("HF_TOKEN")
HUGGINGFACE_MODEL = os.getenv("HUGGINGFACE_MODEL", DEFAULT_HF_MODEL)
HUGGINGFACE_INFERENCE_ENDPOINT = os.getenv("HUGGINGFACE_INFERENCE_ENDPOINT")
HUGGINGFACE_LOCAL_MODEL_PATH = os.getenv("HUGGINGFACE_LOCAL_MODEL_PATH")
DETECTION_BACKEND = os.getenv("DETECTION_BACKEND", "huggingface").lower()

# Groq Settings (used for chat and legacy vision fallback)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

logger.info("Hugging Face API key loaded: %s", bool(HUGGINGFACE_API_KEY))
logger.info("Hugging Face target model: %s", HUGGINGFACE_MODEL)
logger.info("Active detection backend: %s", DETECTION_BACKEND)
logger.info("Groq API key loaded: %s", bool(GROQ_API_KEY))

# =========================================================
# INITIALIZE SERVICES
# =========================================================

app = Flask(__name__)
CORS(app)

hf_classifier = HuggingFaceTrashClassifier(
    api_key=HUGGINGFACE_API_KEY,
    model_name=HUGGINGFACE_MODEL,
    endpoint_url=HUGGINGFACE_INFERENCE_ENDPOINT,
    local_model_path=HUGGINGFACE_LOCAL_MODEL_PATH,
)

groq_client = None
if GROQ_AVAILABLE and GROQ_API_KEY:
    groq_client = Groq(api_key=GROQ_API_KEY)
elif not GROQ_API_KEY:
    logger.warning("GROQ_API_KEY not found in .env (EcoBin chat will be disabled until set).")


# =========================================================
# LEGACY GROQ TAXONOMY (Preserved for backward compatibility)
# =========================================================

WASTE_INFO = {
    "Plastic": {
        "bin": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "action": "Empty the item, rinse if needed, and place it with recyclable or dry waste.",
        "response": "That looks like plastic waste. Empty it if needed and place it in recyclable or dry waste.",
        "warning": False,
    },
    "Paper": {
        "bin": "PAPER / DRY WASTE",
        "points": 5,
        "action": "Keep the paper clean and dry, then place it in paper recycling.",
        "response": "That looks like paper waste. Keep it clean and dry before placing it in paper recycling.",
        "warning": False,
    },
    "Organic": {
        "bin": "ORGANIC / WET WASTE",
        "points": 5,
        "action": "Separate it from packaging and place it in organic or wet waste.",
        "response": "That is organic waste. Separate it from packaging and place it in organic or wet waste.",
        "warning": False,
    },
    "Glass": {
        "bin": "GLASS / RECYCLABLE",
        "points": 10,
        "action": "Empty and rinse it. Handle broken glass carefully and keep it separate.",
        "response": "That looks like glass waste. Handle it carefully and place it in glass recycling.",
        "warning": False,
    },
    "Metal": {
        "bin": "METAL / RECYCLABLE",
        "points": 10,
        "action": "Empty it, rinse it if needed, and place it with recyclable metal.",
        "response": "That looks like recyclable metal. Empty and rinse it before disposal.",
        "warning": False,
    },
    "E-waste": {
        "bin": "AUTHORIZED E-WASTE POINT",
        "points": 20,
        "action": "Do not place this in a regular bin. Take it to an authorized e-waste collection point.",
        "response": "Wait. This needs special handling. Do not place electronics in a regular bin. Take it to an authorized e-waste point.",
        "warning": True,
    },
}

WASTE_CATEGORY_BINS = {
    "WET_WASTE": "GREEN_BIN",
    "DRY_WASTE": "BLUE_BIN",
    "E_WASTE": "YELLOW_BIN",
    "HAZARDOUS_WASTE": "RED_BIN",
    "RECYCLABLE_WASTE": "BLUE_BIN",
}


# =========================================================
# ROUTES
# =========================================================

@app.route("/", methods=["GET"])
def home():
    """Root status and API overview."""
    return jsonify({
        "status": "success",
        "message": "EcoSort AI backend is running!",
        "detection_backend": DETECTION_BACKEND,
        "huggingface_model": HUGGINGFACE_MODEL,
        "huggingface_configured": hf_classifier.is_configured(),
        "groq_configured": bool(GROQ_API_KEY),
    })


@app.route("/health", methods=["GET"])
def health():
    """System health check and configuration audit."""
    return jsonify({
        "status": "healthy",
        "detection_backend": DETECTION_BACKEND,
        "model": {
            "name": HUGGINGFACE_MODEL,
            "provider": "Hugging Face",
            "link": f"https://huggingface.co/{HUGGINGFACE_MODEL}",
            "configured": hf_classifier.is_configured(),
            "has_api_key": bool(HUGGINGFACE_API_KEY),
            "endpoint": hf_classifier.api_url,
            "local_model_path": HUGGINGFACE_LOCAL_MODEL_PATH,
        },
        "chat": {
            "provider": "Groq",
            "configured": bool(GROQ_API_KEY),
        },
    })


@app.route("/detect-waste", methods=["POST"])
def detect_waste():
    """Classifies an uploaded waste image.

    Uses Hugging Face model dvk65/trash-classifier-resnet50 by default.
    Returns normalized waste category, recommended bin, disposal instructions,
    and top classification predictions.
    """
    try:
        # 1. Validate image upload
        if "image" not in request.files:
            return jsonify({
                "error": "No image received. Please attach an image file with key 'image'."
            }), 400

        image_file = request.files["image"]
        if not image_file or image_file.filename == "":
            return jsonify({
                "error": "No image selected. Please select a valid image file."
            }), 400

        image_bytes = image_file.read()
        if not image_bytes:
            return jsonify({
                "error": "The uploaded image file is empty."
            }), 400

        logger.info("Received image '%s' (%d bytes)", image_file.filename, len(image_bytes))

        # Check requested backend (allows query param or form param override, defaults to DETECTION_BACKEND)
        requested_backend = request.args.get("backend") or request.form.get("backend") or DETECTION_BACKEND
        requested_backend = requested_backend.lower()

        # =====================================================
        # HUGGING FACE BACKEND (Default & Primary)
        # =====================================================
        if requested_backend == "huggingface":
            if not hf_classifier.is_configured():
                return jsonify({
                    "error": "Hugging Face API key is missing.",
                    "message": (
                        "HUGGINGFACE_API_KEY is not configured in backend/.env. "
                        "Please obtain a free read token from https://huggingface.co/settings/tokens "
                        "and add HUGGINGFACE_API_KEY=your_token to backend/.env"
                    ),
                    "model": HUGGINGFACE_MODEL,
                }), 401

            try:
                # Classify image with Hugging Face model
                result = hf_classifier.classify_image(image_bytes)
                logger.info(
                    "HF Classification successful: %s (confidence: %.2f)",
                    result["detected_item"],
                    result["confidence"]
                )
                return jsonify(result), 200

            except HuggingFaceAuthError as auth_err:
                logger.error("Hugging Face Auth Error: %s", auth_err.message)
                return jsonify({
                    "error": auth_err.message,
                    "details": auth_err.details,
                    "model": HUGGINGFACE_MODEL,
                }), 401

            except HuggingFacePermissionError as perm_err:
                logger.error("Hugging Face Permission Error (403): %s", perm_err.message)
                return jsonify({
                    "error": "Hugging Face Permission Error (403)",
                    "message": (
                        "Your Hugging Face token lacks the 'Make calls to Inference Providers' permission. "
                        "To fix this: Go to https://huggingface.co/settings/tokens, create a new token, "
                        "and under Permissions check 'Make calls to Inference Providers' (or select a classic 'Read' token). "
                        "Then update HUGGINGFACE_API_KEY in backend/.env."
                    ),
                    "details": perm_err.details,
                    "model": HUGGINGFACE_MODEL,
                }), 403

            except HuggingFaceModelLoadingError as load_err:
                logger.warning("Hugging Face Model is warming up: %s", load_err.message)
                return jsonify({
                    "error": load_err.message,
                    "estimated_time": load_err.details.get("estimated_time"),
                    "is_loading": True,
                    "model": HUGGINGFACE_MODEL,
                }), 503

            except HuggingFaceRateLimitError as rate_err:
                logger.error("Hugging Face Rate Limit: %s", rate_err.message)
                return jsonify({
                    "error": rate_err.message,
                    "model": HUGGINGFACE_MODEL,
                }), 429

            except HuggingFaceInferenceError as hf_err:
                logger.error("Hugging Face Inference Error: %s", hf_err.message)
                return jsonify({
                    "error": hf_err.message,
                    "status_code": hf_err.status_code,
                    "model": HUGGINGFACE_MODEL,
                }), hf_err.status_code

            except ValueError as val_err:
                return jsonify({
                    "error": "Invalid image format.",
                    "details": str(val_err)
                }), 400

        # =====================================================
        # GROQ VISION BACKEND (Optional alternative / fallback)
        # =====================================================
        elif requested_backend == "groq":
            if not GROQ_API_KEY or not groq_client:
                return jsonify({
                    "error": "Groq API key is missing. Configure GROQ_API_KEY in backend/.env"
                }), 401

            return _classify_with_groq(image_bytes, image_file.mimetype or "image/jpeg")

        else:
            return jsonify({
                "error": f"Unsupported backend '{requested_backend}'. Valid options: 'huggingface', 'groq'."
            }), 400

    except Exception as e:
        logger.exception("Unexpected error in /detect-waste: %s", str(e))
        return jsonify({
            "error": "Internal waste detection error.",
            "details": str(e)
        }), 500


def _classify_with_groq(image_bytes: bytes, mime_type: str):
    """Executes legacy Groq vision classification."""
    image_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    decoded = cv2.imdecode(image_buffer, cv2.IMREAD_COLOR)
    if decoded is None:
        return jsonify({"error": "OpenCV could not decode image."}), 400

    h, w = decoded.shape[:2]
    if max(w, h) > 1600:
        scale = 1600 / max(w, h)
        decoded = cv2.resize(decoded, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)

    encoded, buf = cv2.imencode(".jpg", decoded, [cv2.IMWRITE_JPEG_QUALITY, 92])
    base64_image = base64.b64encode(buf.tobytes()).decode("utf-8")
    data_url = f"data:image/jpeg;base64,{base64_image}"

    prompt = """
Identify the main waste item in this image and categorize it for disposal.
Choose exactly ONE category: Plastic, Paper, Organic, Glass, Metal, E-waste.
Return ONLY valid JSON:
{
  "item": "detected item",
  "category": "Plastic",
  "confidence": 0.95,
  "waste_category": "DRY_WASTE",
  "recommended_bin": "BLUE_BIN",
  "disposal_instruction": "Empty and rinse it, then place it in the blue bin."
}
"""
    try:
        completion = groq_client.chat.completions.create(
            model="qwen/qwen3.6-27b",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
            }],
            temperature=0.2,
            max_completion_tokens=150,
            response_format={"type": "json_object"}
        )
        parsed = json.loads(completion.choices[0].message.content)
        category = parsed.get("category", "Plastic")
        waste_data = WASTE_INFO.get(category, WASTE_INFO["Plastic"])

        return jsonify({
            "success": True,
            "detected_item": parsed.get("item", category),
            "waste_category": parsed.get("waste_category", "DRY_WASTE"),
            "recommended_bin": parsed.get("recommended_bin", "BLUE_BIN"),
            "disposal_instruction": parsed.get("disposal_instruction", waste_data["action"]),
            "confidence": float(parsed.get("confidence", 0.9)),
            "model_info": {"name": "qwen3.6-27b", "provider": "Groq Vision"},
            "key": category,
            "item": parsed.get("item", category),
            "category": category,
            "bin": waste_data["bin"],
            "points": waste_data["points"],
            "action": waste_data["action"],
            "response": waste_data["response"],
            "warning": waste_data["warning"],
        })
    except Exception as err:
        return jsonify({"error": f"Groq Vision failed: {err}"}), 502


# =========================================================
# ECOBIN CHAT ROUTE
# =========================================================

@app.route("/chat", methods=["POST"])
def chat():
    """Handles text conversations with EcoBin assistant."""
    if not GROQ_API_KEY or not groq_client:
        return jsonify({
            "error": "Groq API key is missing. Set GROQ_API_KEY in backend/.env to enable EcoBin chat."
        }), 500

    request_data = request.get_json(silent=True)
    if not request_data or "message" not in request_data:
        return jsonify({"error": "No message received."}), 400

    message = request_data["message"]
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Message cannot be empty."}), 400

    system_prompt = """
You are EcoBin, a friendly smart waste-management assistant. Give concise, simple, practical answers
about waste segregation, recycling, composting, plastic, paper, glass, metal, e-waste, and correct disposal.
Keep answers to two or three short sentences unless the user asks for more detail.
"""
    try:
        completion = groq_client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message.strip()}
            ],
            temperature=0.4,
            max_completion_tokens=160
        )
        response_text = completion.choices[0].message.content
        return jsonify({"response": response_text.strip()})
    except Exception as err:
        logger.error("Chat error: %s", str(err))
        return jsonify({"error": f"EcoBin chat is temporarily unavailable: {err}"}), 502


# =========================================================
# SERVER ENTRY POINT
# =========================================================

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "True").lower() in ("true", "1")

    logger.info("Starting EcoSort AI server on http://%s:%d (debug=%s)", host, port, debug)
    app.run(host=host, port=port, debug=debug)
