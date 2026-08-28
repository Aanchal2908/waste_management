# EcoSort AI - Intelligent Waste Assistant

EcoSort AI is an intelligent waste classification and segregation web application. It combines real-time computer vision and a conversational assistant to guide users on proper waste disposal, recycling streams, and composting practices.

---

## Hugging Face Model Integration

### Overview
- **Model Name**: `dvk65/trash-classifier-resnet50`
- **Hugging Face Model Hub**: [https://huggingface.co/dvk65/trash-classifier-resnet50](https://huggingface.co/dvk65/trash-classifier-resnet50)
- **Base Architecture**: ResNet-50 (ImageNet pre-trained backbone fine-tuned on the `dvk65/TrashTypes` dataset)
- **Model Format**: Keras / TensorFlow (`trashclassify_13.keras`)
- **Primary Task**: Computer Vision Image Classification across 13 distinct college campus trash, recycling, and compost items.

### 13 Target Classes & Disposal Bin Mapping
The model classifies inputs into 13 fine-grained categories, which EcoSort AI normalizes into the municipal bin and waste stream taxonomy:

| # | Class Label | EcoSort Display Name | Waste Category | Recommended Bin | Eco Points |
|---|---|---|---|---|---|
| 0 | `apples` | Apple / Fruit Scrap | `WET_WASTE` | **Green Bin** (Organic / Compost) | 5 |
| 1 | `bananas` | Banana / Banana Peel | `WET_WASTE` | **Green Bin** (Organic / Compost) | 5 |
| 2 | `bottles` | Plastic Bottle | `DRY_WASTE` | **Blue Bin** (Recyclable / Dry) | 10 |
| 3 | `cans` | Metal / Aluminium Can | `RECYCLABLE_WASTE` | **Blue Bin** (Recyclable / Metal) | 10 |
| 4 | `cardboard` | Cardboard Box / Packaging | `RECYCLABLE_WASTE` | **Blue Bin** (Paper / Dry) | 5 |
| 5 | `cups` | Disposable Cup | `DRY_WASTE` | **Blue Bin** (Recyclable / Dry) | 10 |
| 6 | `eggshells` | Eggshells | `WET_WASTE` | **Green Bin** (Organic / Wet) | 5 |
| 7 | `generalcompost` | Leftover Food / Compost | `WET_WASTE` | **Green Bin** (Organic / Wet) | 5 |
| 8 | `mixers` | Wooden Coffee Stirrer | `DRY_WASTE` | **Blue Bin** (Dry / Compost) | 5 |
| 9 | `peels` | Orange / Citrus Peel | `WET_WASTE` | **Green Bin** (Organic / Wet) | 5 |
| 10 | `plasticbags` | Plastic Bag | `DRY_WASTE` | **Blue Bin** (Recyclable / Dry) | 10 |
| 11 | `plastics` | Plastic Wrapper / Film | `DRY_WASTE` | **Blue Bin** (Recyclable / Dry) | 10 |
| 12 | `tissues` | Tissue Paper / Napkin | `DRY_WASTE` | **Blue Bin** (Paper / Dry) | 5 |

---

## Integration Architecture

The application follows a clean, modular service architecture that separates user interface code from external machine learning services:

```
┌────────────────────────────────────────────────────────┐
│                   Frontend (Web UI)                    │
│   • Camera Scanner Frame (Webcam Video & Capture)      │
│   • Direct Photo Upload (<input type="file">)          │
│   • Live Dustbin Character State & Speech Synthesis    │
│   • Real-Time Result Card & Top-3 Probability Bars     │
└───────────────────────────┬────────────────────────────┘
                            │ POST /detect-waste (multipart/form-data)
                            ▼
┌────────────────────────────────────────────────────────┐
│                 Flask Backend (app.py)                 │
│   • Image validation (non-empty, format, dimensions)   │
│   • OpenCV preprocessing (auto-resize, RGB/JPEG)       │
│   • Error boundary & HTTP status translation           │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│     Hugging Face Service (hf_trash_classifier.py)      │
│   • Authenticated HTTP request to HF Inference API     │
│   • Or Local Keras ResNet-50 inference if available    │
│   • Error handling (401 Auth, 503 Warm-up, 429 Limit)  │
│   • Normalization into EcoSort waste & bin taxonomy    │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│             Hugging Face Model / Endpoint              │
│       https://huggingface.co/dvk65/trash-classifier-resnet50  │
└────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
waste_management/
├── backend/
│   ├── app.py                      # Flask API endpoints (/detect-waste, /health, /chat)
│   ├── services/
│   │   ├── __init__.py
│   │   └── hf_trash_classifier.py  # Hugging Face ResNet-50 service & normalizer
│   ├── .env.example                # Example environment configuration
│   ├── requirements.txt            # Python dependencies (UTF-8)
│   ├── plastic.jpg                 # Sample test image (plastic bottle)
│   ├── test_vision.py              # Quick command-line test script
│   └── test_hf_integration.py      # Automated unit & integration test suite
├── frontend/
│   ├── index.html                  # Main application UI with model badge
│   ├── script.js                   # Client logic (camera, file upload, result display)
│   └── style.css                   # Responsive styles & prediction distribution bars
└── Readme.md                       # Comprehensive documentation
```

---

## Environment Variables & Configuration

Create a `.env` file inside the `backend/` directory based on `.env.example`:

```bash
cd backend
cp .env.example .env
```

Configure the following variables in `backend/.env`:

| Variable | Required | Default | Description |
|---|---|---|---|
| `HUGGINGFACE_API_KEY` | **Yes** (for API) | None | Your Hugging Face User Access Token (read permission). Get it from [https://huggingface.co/settings/tokens](https://huggingface.co/settings/tokens). |
| `HUGGINGFACE_MODEL` | No | `dvk65/trash-classifier-resnet50` | Model repository on Hugging Face Hub. |
| `HUGGINGFACE_INFERENCE_ENDPOINT` | No | None | Optional dedicated Hugging Face Inference Endpoint URL. |
| `HUGGINGFACE_LOCAL_MODEL_PATH` | No | None | Optional path to local `.keras` weights if running offline with TensorFlow. |
| `DETECTION_BACKEND` | No | `huggingface` | Active model backend: `huggingface` or `groq`. |
| `GROQ_API_KEY` | No | None | Optional Groq API key for EcoBin conversational assistant (`/chat`). |
| `FLASK_HOST` | No | `127.0.0.1` | Local bind address for Flask server. |
| `FLASK_PORT` | No | `5000` | Local port for Flask server. |

> [!CAUTION]
> Never commit your real `.env` file or API tokens to source control. `backend/.gitignore` is already configured to ignore `.env`.

---

## Installation & Setup

### Prerequisites
- Python 3.9+ (Python 3.10 - 3.14 supported)
- Modern web browser (Chrome, Safari, Firefox, Edge)

### 1. Install Dependencies
```bash
cd "waste_management/backend"
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env and paste your HUGGINGFACE_API_KEY
```

### 3. Run Automated Tests
Verify that all unit and integration tests pass:
```bash
python3 -m unittest test_hf_integration.py
```

### 4. Start the Backend Server
```bash
python3 app.py
```
The server will start on `http://127.0.0.1:5000`.

### 5. Launch the Frontend
Open `frontend/index.html` in your web browser:
```bash
# On macOS:
open ../frontend/index.html
```

---

## How to Test the Feature

### Realistic Test Case 1: Photo Upload (No Webcam Required)
1. Open the web application in your browser (`frontend/index.html`).
2. In section **02 WASTE SCANNER**, locate the upload control: **"↑ Or upload a photo"**.
3. Select the provided test sample: `waste_management/backend/plastic.jpg`.
4. Observe the analysis animation:
   - "Preprocessing image..."
   - "Sending to Hugging Face ResNet-50..."
   - "Classifying waste material..."
5. **Expected Result**:
   - The result card displays **Plastic Bottle** (`DRY_WASTE`).
   - Recommended Bin shows **BLUE_BIN** (`RECYCLABLE / DRY WASTE`).
   - Confidence score and the **MODEL PREDICTIONS** distribution bar display the top predictions (`bottles`, `plastics`, etc.).
   - Model metadata links directly to `dvk65/trash-classifier-resnet50`.
   - Eco Points increment by `+10` and the plant growth animation triggers.
   - EcoBin character animates and speaks the disposal advice.

### Realistic Test Case 2: Live Webcam Scan
1. Click **"◉ Start Camera"** to activate your webcam stream.
2. Hold a plastic bottle, soda can, or apple scrap in front of the lens.
3. Click **"⌕ Detect Waste"**.
4. The canvas frame captures the video frame, encodes it as a JPEG, and transmits it to the backend.
5. The result card renders the matching classification from the 13 classes.

### Realistic Test Case 3: Command-Line Test Script
You can test the backend pipeline directly from the command line:
```bash
cd "waste_management/backend"
python3 test_vision.py
```

---

## API Reference

### 1. Detect Waste (`POST /detect-waste`)
Accepts a multipart form with an image file.

**Request**:
- `image`: Image binary file (JPEG, PNG, WebP).
- `backend` (optional): `huggingface` (default) or `groq`.

**Response (200 OK)**:
```json
{
  "success": true,
  "detected_item": "Plastic Bottle",
  "waste_category": "DRY_WASTE",
  "recommended_bin": "BLUE_BIN",
  "confidence": 0.942,
  "disposal_instruction": "Empty any remaining liquid, rinse lightly, crush, and place in the blue recyclable dry waste bin.",
  "top_predictions": [
    {
      "raw_label": "bottles",
      "resolved_class": "bottles",
      "display_name": "Plastic Bottle",
      "waste_category": "DRY_WASTE",
      "recommended_bin": "BLUE_BIN",
      "score": 0.942
    },
    {
      "raw_label": "plastics",
      "resolved_class": "plastics",
      "display_name": "Plastic Wrapper / Packaging",
      "waste_category": "DRY_WASTE",
      "recommended_bin": "BLUE_BIN",
      "score": 0.038
    }
  ],
  "model_info": {
    "name": "dvk65/trash-classifier-resnet50",
    "provider": "Hugging Face Inference",
    "architecture": "ResNet-50",
    "huggingface_url": "https://huggingface.co/dvk65/trash-classifier-resnet50"
  },
  "points": 10,
  "bin": "RECYCLABLE / DRY WASTE"
}
```

### 2. Health & Model Audit (`GET /health`)
Returns real-time backend operational status and whether Hugging Face credentials are set.

---

## Troubleshooting & Common Errors

| Issue | Status Code | Cause | Resolution |
|---|---|---|---|
| `Hugging Face API key is missing` | 401 | `HUGGINGFACE_API_KEY` is not set in `.env` | Obtain a free user access token from [Hugging Face Settings](https://huggingface.co/settings/tokens) and paste into `backend/.env`. |
| `Hugging Face authorization failed` | 401 | Token is invalid, mistyped, or revoked | Verify your token on Hugging Face and ensure no trailing whitespace in `.env`. |
| `Model is currently loading` | 503 | Serverless model cold start / warming up | Wait 15–20 seconds and click the **"↻ Retry Detection"** button on the UI. |
| `Rate limit reached` | 429 | Free tier Hugging Face request quota exceeded | Wait a minute before retrying, or configure a dedicated Inference Endpoint. |
| `Connection Error` in Frontend | N/A | Flask server is not running on port 5000 | Run `python3 app.py` from the `backend/` directory. |

---

## Limitations
1. **Domain Scope**: The model is fine-tuned on the 13 college trash categories from `dvk65/TrashTypes`. Non-waste objects or rare specialized items will map to the closest visual category among the 13 classes.
2. **Cold Starts**: When calling newly invoked serverless models on Hugging Face, an initial 503 response may occur while weights load into server memory. The UI handles this gracefully with an automatic status notice and retry button.
