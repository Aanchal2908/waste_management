import os
import json
import base64

import cv2
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from groq import APIError, APIConnectionError, APIStatusError, Groq, RateLimitError


# =========================================================
# LOAD ENVIRONMENT VARIABLES
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(
    os.path.join(BASE_DIR, ".env")
)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

print("Groq API key loaded:", bool(GROQ_API_KEY))


# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)

CORS(app)


# =========================================================
# GROQ CLIENT
# =========================================================

if not GROQ_API_KEY:
    print("WARNING: GROQ_API_KEY not found in .env")

client = Groq(
    api_key=GROQ_API_KEY
)


# =========================================================
# WASTE INFORMATION
# =========================================================

WASTE_INFO = {

    "Plastic": {
        "bin": "RECYCLABLE / DRY WASTE",
        "points": 10,
        "action": (
            "Empty the item and place it with "
            "appropriate recyclable or dry waste."
        ),
        "response": (
            "That looks like plastic waste. "
            "Empty it if needed and place it "
            "in recyclable or dry waste."
        ),
        "warning": False
    },

    "Paper": {
        "bin": "PAPER / DRY WASTE",
        "points": 5,
        "action": (
            "Keep the paper clean and dry, "
            "then place it in paper recycling."
        ),
        "response": (
            "That looks like paper waste. "
            "Keep it clean and dry before "
            "placing it in paper recycling."
        ),
        "warning": False
    },

    "Organic": {
        "bin": "ORGANIC / WET WASTE",
        "points": 5,
        "action": (
            "Separate it from packaging and "
            "place it in organic or wet waste."
        ),
        "response": (
            "That is organic waste. Separate it "
            "from packaging and place it in "
            "organic or wet waste."
        ),
        "warning": False
    },

    "Glass": {
        "bin": "GLASS / RECYCLABLE",
        "points": 10,
        "action": (
            "Empty and rinse it. Handle broken "
            "glass carefully and keep it separate."
        ),
        "response": (
            "That looks like glass waste. "
            "Handle it carefully and place it "
            "in glass recycling."
        ),
        "warning": False
    },

    "Metal": {
        "bin": "METAL / RECYCLABLE",
        "points": 10,
        "action": (
            "Empty it, rinse it if needed, "
            "and place it with recyclable metal."
        ),
        "response": (
            "That looks like recyclable metal. "
            "Empty and rinse it before disposal."
        ),
        "warning": False
    },

    "E-waste": {
        "bin": "AUTHORIZED E-WASTE POINT",
        "points": 20,
        "action": (
            "Do not place this in a regular bin. "
            "Take it to an authorized e-waste "
            "collection point."
        ),
        "response": (
            "Wait. This needs special handling. "
            "Do not place electronics in a regular "
            "bin. Take it to an authorized "
            "e-waste point."
        ),
        "warning": True
    }
}


# =========================================================
# WASTE CATEGORIZATION
# =========================================================

WASTE_CATEGORY_BINS = {
    "WET_WASTE": "GREEN_BIN",
    "DRY_WASTE": "BLUE_BIN",
    "E_WASTE": "YELLOW_BIN",
    "HAZARDOUS_WASTE": "RED_BIN",
    "RECYCLABLE_WASTE": "BLUE_BIN"
}

MINIMUM_CATEGORIZATION_CONFIDENCE = 0.55


# =========================================================
# IMAGE PREPROCESSING
# =========================================================

MAX_IMAGE_DIMENSION = 1600


def preprocess_image(image_bytes, original_mime_type):
    """Validate an uploaded image with OpenCV and resize only when needed."""

    image_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    decoded_image = cv2.imdecode(image_buffer, cv2.IMREAD_COLOR)

    if decoded_image is None or decoded_image.size == 0:
        raise ValueError("OpenCV could not decode the uploaded image.")

    height, width = decoded_image.shape[:2]

    if height <= 0 or width <= 0:
        raise ValueError("The uploaded image has invalid dimensions.")

    largest_dimension = max(width, height)

    # Camera captures at or below this limit are kept byte-for-byte intact so
    # preprocessing does not introduce needless re-encoding quality loss.
    if largest_dimension <= MAX_IMAGE_DIMENSION:
        return image_bytes, original_mime_type, width, height, False

    scale = MAX_IMAGE_DIMENSION / largest_dimension
    resized_image = cv2.resize(
        decoded_image,
        (round(width * scale), round(height * scale)),
        interpolation=cv2.INTER_AREA
    )

    encoded, processed_buffer = cv2.imencode(
        ".jpg",
        resized_image,
        [cv2.IMWRITE_JPEG_QUALITY, 92]
    )

    if not encoded:
        raise ValueError("OpenCV could not encode the processed image.")

    return processed_buffer.tobytes(), "image/jpeg", width, height, True


# =========================================================
# HOME ROUTE
# =========================================================

@app.route("/")
def home():

    return jsonify({
        "status": "success",
        "message": "EcoSort AI backend is running!"
    })


# =========================================================
# WASTE DETECTION ROUTE
# =========================================================

@app.route("/detect-waste", methods=["POST"])
def detect_waste():

    try:

        # -------------------------------------------------
        # CHECK API KEY
        # -------------------------------------------------

        if not GROQ_API_KEY:

            return jsonify({
                "error": "Groq API key is missing."
            }), 500


        # -------------------------------------------------
        # CHECK IMAGE
        # -------------------------------------------------

        if "image" not in request.files:

            return jsonify({
                "error": "No image received."
            }), 400


        image = request.files["image"]


        if image.filename == "":

            return jsonify({
                "error": "No image selected."
            }), 400


        # -------------------------------------------------
        # READ IMAGE
        # -------------------------------------------------

        image_bytes = image.read()


        if not image_bytes:

            return jsonify({
                "error": "Image is empty."
            }), 400


        print(
            "Received image:",
            image.filename
        )

        print(
            "Image size:",
            len(image_bytes),
            "bytes"
        )


        # -------------------------------------------------
        # VALIDATE AND PREPROCESS WITH OPENCV
        # -------------------------------------------------

        mime_type = image.mimetype or "image/jpeg"

        try:

            processed_image_bytes, mime_type, width, height, was_resized = (
                preprocess_image(image_bytes, mime_type)
            )

        except ValueError as image_error:

            return jsonify({
                "error": "Invalid image.",
                "details": str(image_error)
            }), 400


        print(
            "OpenCV image dimensions:",
            f"{width}x{height}",
            "(resized)" if was_resized else "(original kept)"
        )


        # -------------------------------------------------
        # CONVERT PROCESSED IMAGE TO BASE64
        # -------------------------------------------------

        base64_image = base64.b64encode(
            processed_image_bytes
        ).decode("utf-8")


        image_data_url = (
            f"data:{mime_type};base64,"
            f"{base64_image}"
        )


        # -------------------------------------------------
        # SHORT VISION PROMPT
        # -------------------------------------------------

        prompt = """
Identify the main waste item in this image and categorize it for disposal.

Choose exactly ONE category:

Plastic
Paper
Organic
Glass
Metal
E-waste

Return ONLY a valid JSON object.

Format:

{
  "item": "detected item",
  "category": "Plastic",
  "confidence": 0.95,
  "waste_category": "DRY_WASTE",
  "recommended_bin": "BLUE_BIN",
  "disposal_instruction": "Empty and rinse it, then place it in the blue bin."
}

The category MUST be exactly one of:
Plastic, Paper, Organic, Glass, Metal, E-waste.

The waste_category MUST be exactly one of:
WET_WASTE, DRY_WASTE, E_WASTE, HAZARDOUS_WASTE, RECYCLABLE_WASTE, UNKNOWN.

Use these bin mappings:
WET_WASTE -> GREEN_BIN
DRY_WASTE -> BLUE_BIN
RECYCLABLE_WASTE -> BLUE_BIN
E_WASTE -> YELLOW_BIN
HAZARDOUS_WASTE -> RED_BIN
UNKNOWN -> UNKNOWN

Examples: plastic bottle = DRY_WASTE / BLUE_BIN; banana peel = WET_WASTE /
GREEN_BIN; paper or newspaper = RECYCLABLE_WASTE / BLUE_BIN; battery =
HAZARDOUS_WASTE / RED_BIN; old electronic device = E_WASTE / YELLOW_BIN.

If the object is unclear or your confidence is below 0.55, use "Unknown item",
set waste_category and recommended_bin to UNKNOWN, and do not guess. For a
battery, use E-waste as the legacy category while using HAZARDOUS_WASTE as the
waste_category.
"""


        # -------------------------------------------------
        # CALL GROQ VISION
        # -------------------------------------------------

        print("Sending image to Groq Vision...")


        try:

            completion = client.chat.completions.create(

                model="qwen/qwen3.6-27b",

                messages=[
                    {
                        "role": "user",

                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            },

                            {
                                "type": "image_url",

                                "image_url": {
                                    "url": image_data_url
                                }
                            }
                        ]
                    }
                ],

                reasoning_effort="none",

                temperature=0.2,

                max_completion_tokens=150,

                response_format={
                    "type": "json_object"
                }
            )

        except RateLimitError as groq_error:

            print("Groq rate limit error:", str(groq_error))

            return jsonify({
                "error": "Groq rate limit reached. Please try again shortly."
            }), 429

        except (APIConnectionError, APIStatusError, APIError) as groq_error:

            print("Groq API error:", str(groq_error))

            return jsonify({
                "error": "Groq Vision is temporarily unavailable. Please try again."
            }), 502


        # -------------------------------------------------
        # GET AI RESPONSE
        # -------------------------------------------------

        ai_text = (
            completion
            .choices[0]
            .message
            .content
        )


        print("==============================")
        print("RAW GROQ RESPONSE:")
        print(repr(ai_text))
        print("==============================")


        # -------------------------------------------------
        # EMPTY RESPONSE CHECK
        # -------------------------------------------------

        if not ai_text:

            return jsonify({
                "error": "Groq returned an empty response."
            }), 500


        # -------------------------------------------------
        # PARSE JSON
        # -------------------------------------------------

        try:

            result = json.loads(
                ai_text
            )

        except json.JSONDecodeError:

            print(
                "Invalid JSON from Groq:"
            )

            print(ai_text)

            return jsonify({

                "error":
                    "Groq returned invalid JSON.",

                "raw_response":
                    ai_text

            }), 500


        # -------------------------------------------------
        # EXTRACT AI RESULT
        # -------------------------------------------------

        category = result.get(
            "category"
        )

        item = result.get(
            "item",
            "Unknown waste"
        )

        confidence = result.get(
            "confidence",
            0
        )

        waste_category = result.get(
            "waste_category",
            "UNKNOWN"
        )

        disposal_instruction = result.get(
            "disposal_instruction",
            ""
        )


        print(
            "Detected item:",
            item
        )

        print(
            "Detected category:",
            category
        )

        print(
            "Confidence:",
            confidence
        )


        # -------------------------------------------------
        # NORMALIZE CATEGORY
        # -------------------------------------------------

        if isinstance(category, str):

            category = category.strip()


        if isinstance(waste_category, str):

            waste_category = waste_category.strip().upper()

        else:

            waste_category = "UNKNOWN"


        try:

            confidence = float(confidence)

        except (TypeError, ValueError):

            confidence = 0


        if 1 < confidence <= 100:

            confidence /= 100


        confidence = max(0, min(confidence, 1))


        if waste_category not in WASTE_CATEGORY_BINS:

            waste_category = "UNKNOWN"


        if confidence < MINIMUM_CATEGORIZATION_CONFIDENCE:

            waste_category = "UNKNOWN"


        if waste_category == "UNKNOWN":

            unknown_message = (
                "I could not identify this item confidently. Please take a "
                "clearer photo and avoid guessing which bin to use."
            )

            return jsonify({
                "success": True,
                "detected_item": "Unknown item",
                "waste_category": "UNKNOWN",
                "recommended_bin": "UNKNOWN",
                "confidence": confidence,
                "disposal_instruction": unknown_message,
                "key": "Unknown",
                "item": "Unknown item",
                "category": "Unknown",
                "bin": "UNKNOWN",
                "points": 0,
                "action": unknown_message,
                "response": unknown_message,
                "warning": False
            })


        # -------------------------------------------------
        # VALIDATE CATEGORY
        # -------------------------------------------------

        if category not in WASTE_INFO:

            return jsonify({

                "error":
                    "Unknown waste category.",

                "ai_result":
                    result

            }), 422


        # -------------------------------------------------
        # GET WASTE INFORMATION
        # -------------------------------------------------

        waste_data = WASTE_INFO[
            category
        ]

        recommended_bin = WASTE_CATEGORY_BINS[
            waste_category
        ]


        if not isinstance(disposal_instruction, str) or not disposal_instruction.strip():

            disposal_instruction = waste_data["action"]

        else:

            disposal_instruction = disposal_instruction.strip()


        # -------------------------------------------------
        # CREATE FINAL RESULT
        # -------------------------------------------------

        final_result = {

            "success":
                True,

            "detected_item":
                item,

            "waste_category":
                waste_category,

            "recommended_bin":
                recommended_bin,

            "disposal_instruction":
                disposal_instruction,

            "key":
                category,

            "item":
                item,

            "category":
                category,

            "confidence":
                confidence,

            "bin":
                waste_data["bin"],

            "points":
                waste_data["points"],

            "action":
                waste_data["action"],

            "response":
                waste_data["response"],

            "warning":
                waste_data["warning"]
        }


        # -------------------------------------------------
        # PRINT FINAL RESULT
        # -------------------------------------------------

        print("==============================")
        print("FINAL RESULT:")
        print(final_result)
        print("==============================")


        # -------------------------------------------------
        # SEND RESULT TO FRONTEND
        # -------------------------------------------------

        return jsonify(
            final_result
        )


    # =====================================================
    # ERROR HANDLING
    # =====================================================

    except Exception as e:

        print("==============================")
        print("ERROR:")
        print(str(e))
        print("==============================")


        return jsonify({

            "error":
                "Vision AI failed.",

            "details":
                str(e)

        }), 500


# =========================================================
# ECOBIN CHAT ROUTE
# =========================================================

@app.route("/chat", methods=["POST"])
def chat():

    if not GROQ_API_KEY:

        return jsonify({
            "error": "Groq API key is missing."
        }), 500


    request_data = request.get_json(silent=True)

    if not request_data or "message" not in request_data:

        return jsonify({
            "error": "No message received."
        }), 400


    message = request_data["message"]

    if not isinstance(message, str) or not message.strip():

        return jsonify({
            "error": "Message cannot be empty."
        }), 400


    system_prompt = """
You are EcoBin, a friendly smart waste-management assistant for a student
prototype. Give concise, simple, practical answers about waste segregation,
recycling, composting, plastic, paper, glass, metal, e-waste, and correct
disposal. Be encouraging and safety-conscious. Do not claim that you can see,
detect, or identify a physical item; explain that image identification requires
the separate waste-detection scan. When local disposal rules vary, recommend
checking the local authority's guidance. Keep answers to two or three short
sentences unless the user asks for more detail.
"""


    try:

        completion = client.chat.completions.create(

            model="openai/gpt-oss-20b",

            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": message.strip()
                }
            ],

            temperature=0.4,

            max_completion_tokens=160
        )

    except RateLimitError as groq_error:

        print("Groq chat rate limit error:", str(groq_error))

        return jsonify({
            "error": "Groq rate limit reached. Please try again shortly."
        }), 429

    except (APIConnectionError, APIStatusError, APIError) as groq_error:

        print("Groq chat API error:", str(groq_error))

        return jsonify({
            "error": "EcoBin chat is temporarily unavailable. Please try again."
        }), 502


    response_text = completion.choices[0].message.content

    if not response_text:

        return jsonify({
            "error": "EcoBin returned an empty response."
        }), 502


    return jsonify({
        "response": response_text.strip()
    })


# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
