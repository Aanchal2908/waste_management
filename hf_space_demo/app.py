"""
Hugging Face Space Demo & API for dvk65/trash-classifier-resnet50
EcoSort AI - Waste Classification & Disposal Guide
"""

import os
import numpy as np
from PIL import Image
import gradio as gr
import gradio_client.utils as client_utils
from huggingface_hub import hf_hub_download

import tensorflow as tf

_orig_json_schema_to_python_type = client_utils.json_schema_to_python_type


def _patched_json_schema_to_python_type(schema, defs=None):
    if isinstance(schema, bool):
        return "Any"
    if defs is not None:
        try:
            return _orig_json_schema_to_python_type(schema, defs)
        except TypeError:
            pass
    return _orig_json_schema_to_python_type(schema)


client_utils.json_schema_to_python_type = _patched_json_schema_to_python_type

if hasattr(client_utils, "_json_schema_to_python_type"):
    _orig_internal = client_utils._json_schema_to_python_type

    def _patched_internal(schema, defs=None):
        if isinstance(schema, bool):
            return "Any"
        return _orig_internal(schema, defs)

    client_utils._json_schema_to_python_type = _patched_internal

if hasattr(client_utils, "get_type"):
    _orig_get_type = client_utils.get_type

    def _patched_get_type(schema):
        if isinstance(schema, bool):
            return "Any"
        return _orig_get_type(schema)

    client_utils.get_type = _patched_get_type

try:
    from starlette.templating import Jinja2Templates

    _orig_template_response = Jinja2Templates.TemplateResponse

    def _patched_template_response(self, *args, **kwargs):
        if args and isinstance(args[0], str):
            name = args[0]
            context = args[1] if len(args) > 1 else kwargs.get("context", {})
            request = context.get("request") if isinstance(context, dict) else None
            return _orig_template_response(self, request=request, name=name, context=context)
        return _orig_template_response(self, *args, **kwargs)

    Jinja2Templates.TemplateResponse = _patched_template_response
except Exception:
    pass

# ==============================================================================
# Model Configuration & Download
# ==============================================================================
REPO_ID = "dvk65/trash-classifier-resnet50"
MODEL_FILENAME = "trashclassify_13.keras"

print(f"Downloading model '{MODEL_FILENAME}' from Hugging Face Hub '{REPO_ID}'...")
model_path = hf_hub_download(
    repo_id=REPO_ID,
    filename=MODEL_FILENAME,
)
print(f"Model downloaded to: {model_path}")
print("Loading Keras model...")

RESNET_PREPROCESS = tf.keras.applications.resnet50.preprocess_input

model = tf.keras.models.load_model(
    model_path,
    custom_objects={
        "preprocess_input": RESNET_PREPROCESS,
    },
    safe_mode=False,
)

print("Model loaded successfully!")

# Target classes matching dvk65/trash-classifier-resnet50
TARGET_CLASSES = [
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

# Domain taxonomy and municipal segregation rules
CLASS_INFO = {
    "apples": {
        "display": "Apple / Fruit Scrap",
        "category": "WET_WASTE",
        "bin": "GREEN BIN (Organic / Compost)",
        "emoji": "🍎",
        "action": "Deposit into the green composting bin for organic decomposition.",
        "points": 5,
    },
    "bananas": {
        "display": "Banana / Peel",
        "category": "WET_WASTE",
        "bin": "GREEN BIN (Organic / Compost)",
        "emoji": "🍌",
        "action": "Place in the green compost bin. Banana peels make high-potassium compost.",
        "points": 5,
    },
    "bottles": {
        "display": "Plastic Bottle",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Recyclable / Dry)",
        "emoji": "🍾",
        "action": "Empty liquids, rinse lightly, crush, and place in the blue recycling bin.",
        "points": 10,
    },
    "cans": {
        "display": "Aluminium / Metal Can",
        "category": "RECYCLABLE_WASTE",
        "bin": "BLUE BIN (Recyclable / Metal)",
        "emoji": "🥫",
        "action": "Rinse clean, crush flat, and place in the blue recyclable bin.",
        "points": 10,
    },
    "cardboard": {
        "display": "Cardboard Box / Packaging",
        "category": "RECYCLABLE_WASTE",
        "bin": "BLUE BIN (Paper & Cardboard)",
        "emoji": "📦",
        "action": "Flatten box completely, keep dry, and place into the blue paper bin.",
        "points": 5,
    },
    "cups": {
        "display": "Disposable Cup",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Dry Waste)",
        "emoji": "🥤",
        "action": "Empty completely, remove lid/straw, and place in dry waste.",
        "points": 5,
    },
    "eggshells": {
        "display": "Eggshells",
        "category": "WET_WASTE",
        "bin": "GREEN BIN (Organic / Compost)",
        "emoji": "🥚",
        "action": "Crush lightly and place in the green organic bin for calcium enrichment.",
        "points": 5,
    },
    "generalcompost": {
        "display": "Leftover Food / Mixed Compost",
        "category": "WET_WASTE",
        "bin": "GREEN BIN (Wet / Organic)",
        "emoji": "🍲",
        "action": "Scrape leftover food into the green organic compost bin.",
        "points": 5,
    },
    "mixers": {
        "display": "Wooden Coffee Stirrer",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Dry Waste)",
        "emoji": "🥢",
        "action": "Place in the dry waste bin or home compost if untreated wood.",
        "points": 5,
    },
    "peels": {
        "display": "Citrus / Fruit Peels",
        "category": "WET_WASTE",
        "bin": "GREEN BIN (Organic / Compost)",
        "emoji": "🍊",
        "action": "Deposit into the green composting bin.",
        "points": 5,
    },
    "plasticbags": {
        "display": "Plastic Bag / Film",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Dry Waste)",
        "emoji": "🛍️",
        "action": "Tie tightly and deposit into designated soft-plastic collection or dry bin.",
        "points": 5,
    },
    "plastics": {
        "display": "Plastic Packaging / Wrapper",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Recyclable Dry)",
        "emoji": "🧴",
        "action": "Ensure food residues are cleared and place into the blue dry waste bin.",
        "points": 10,
    },
    "tissues": {
        "display": "Tissue Paper / Napkin",
        "category": "DRY_WASTE",
        "bin": "BLUE BIN (Dry Waste)",
        "emoji": "🧻",
        "action": "Soiled tissues go to general dry waste; clean paper scraps can be composted.",
        "points": 5,
    },
}


def classify_trash(image: Image.Image):
    """
    Classifies an input PIL image into one of 13 trash classes
    and returns probability breakdown, disposal recommendation, and raw JSON.
    """
    if image is None:
        return {}, "Please provide or upload an image.", {}

    # Resize to 224x224 RGB as expected by ResNet-50
    rgb_image = image.convert("RGB").resize((224, 224))
    img_array = np.array(rgb_image, dtype=np.float32)

    # Note: dvk65/trash-classifier-resnet50 model already contains
    # Resizing and preprocess_input as internal layers (Layer 1 and Layer 2).
    # Passing raw RGB [0, 255] enables clean, single preprocessing.
    img_batch = np.expand_dims(img_array, axis=0)

    # Run inference
    predictions = model.predict(img_batch)
    probs = predictions[0]

    # Convert logits to probabilities if not already softmax
    if np.sum(probs) > 1.05 or np.any(probs < 0):
        exp_p = np.exp(probs - np.max(probs))
        probs = exp_p / np.sum(exp_p)

    # Build Gradio label dictionary
    conf_dict = {}
    for idx, class_name in enumerate(TARGET_CLASSES):
        display_label = CLASS_INFO[class_name]["display"]
        conf_dict[display_label] = float(probs[idx])

    top_idx = int(np.argmax(probs))
    top_class = TARGET_CLASSES[top_idx]
    top_prob = float(probs[top_idx])
    info = CLASS_INFO[top_class]

    # Build human-readable markdown recommendation
    markdown_result = f"""
### {info['emoji']} **{info['display']}** ({top_prob * 100:.1f}% Confidence)

- **Waste Category**: `{info['category']}`
- **Recommended Bin**: **{info['bin']}**
- **Action**: {info['action']}
- **Eco Points**: `+{info['points']} points`
"""

    # Build structured JSON payload compatible with EcoSort backend
    structured_json = {
        "success": True,
        "detected_item": info["display"],
        "waste_category": info["category"],
        "recommended_bin": info["bin"].split()[0],
        "confidence": round(top_prob, 4),
        "disposal_instruction": info["action"],
        "points": info["points"],
        "top_predictions": [
            {
                "label": TARGET_CLASSES[i],
                "display": CLASS_INFO[TARGET_CLASSES[i]]["display"],
                "score": round(float(probs[i]), 4),
            }
            for i in np.argsort(probs)[::-1][:3]
        ],
        "model_info": {
            "name": REPO_ID,
            "architecture": "ResNet-50",
            "classes": len(TARGET_CLASSES),
        },
    }

    return conf_dict, markdown_result, structured_json


# ==============================================================================
# Gradio User Interface
# ==============================================================================
with gr.Blocks(title="EcoSort AI - ResNet50 Waste Classifier", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        """
        # ♻️ EcoSort AI — ResNet-50 Waste Classifier
        ### Powered by [`dvk65/trash-classifier-resnet50`](https://huggingface.co/dvk65/trash-classifier-resnet50)
        Upload a photo or capture an image with your webcam to classify campus waste and get proper bin disposal guidelines.
        """
    )

    with gr.Row():
        with gr.Column():
            input_image = gr.Image(type="pil", label="Waste Photo / Camera Input", sources=["upload", "webcam"])
            classify_btn = gr.Button("🔍 Classify Waste", variant="primary", size="lg")

        with gr.Column():
            label_output = gr.Label(num_top_classes=4, label="Class Probabilities")
            markdown_output = gr.Markdown(label="Disposal Guidelines")
            json_output = gr.JSON(label="Structured EcoSort API Output")

    classify_btn.click(
        fn=classify_trash,
        inputs=[input_image],
        outputs=[label_output, markdown_output, json_output],
        api_name="predict",
    )

if __name__ == "__main__":
    demo.launch()
