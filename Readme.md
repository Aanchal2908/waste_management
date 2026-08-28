# EcoSort AI - Smart Waste Classification & Sustainable Disposal Platform

EcoSort AI is an intelligent waste classification and segregation web application. It combines real-time computer vision and a conversational assistant to guide users on proper waste disposal, recycling streams, and municipal segregation guidelines.

---

## Architecture Overview

**The existing main frontend (`frontend/index.html`) is the product.** The Hugging Face ResNet-50 model serves as the machine learning engine behind the application. The standalone Gradio Space demo (`hf_space_demo/`) is provided exclusively for isolated model testing and development.

```text
┌────────────────────────────────────────────────────────┐
│               EcoSort AI Main Frontend                 │
│                 (frontend/index.html)                  │
│   • Live Webcam Feed (Center-Square Viewfinder)        │
│   • Direct Photo Upload (<input type="file">)          │
│   • In-Viewfinder Photo Preview                        │
│   • Dustbin Character Animation & Voice Feedback       │
│   • Detailed Result Card, Top Predictions, Eco Points  │
└───────────────────────────┬────────────────────────────┘
                            │
                            │ POST /detect-waste (multipart/form-data)
                            ▼
┌────────────────────────────────────────────────────────┐
│                 Flask Backend API                      │
│                  (backend/app.py)                      │
│   • File format & size validation                      │
│   • OpenCV image preprocessing (RGB / JPEG normalizer) │
│   • Structured error boundaries (400, 401, 403, 502)   │
└───────────────────────────┬────────────────────────────┘
                            │
                            │ classify_image(image_bytes)
                            ▼
┌────────────────────────────────────────────────────────┐
│       Hugging Face Service Layer                       │
│       (backend/services/hf_trash_classifier.py)        │
│   • Multi-tier inference routing:                      │
│     1. Local/Remote Gradio Space API (port 7860)       │
│     2. Direct In-Process Keras / ResNet-50 Engine      │
│     3. Hugging Face Inference API / Dedicated Endpoint │
│   • Automatic Hub weight download & caching            │
│   • Normalization into municipal waste & bin taxonomy  │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│             Hugging Face ResNet-50 Model               │
│         dvk65/trash-classifier-resnet50                │
└────────────────────────────────────────────────────────┘
```

---

## Currently Supported / Verified Waste Types

Although the underlying ResNet-50 model contains 13 classes, the current application focuses on a smaller set of validated waste types. Additional classes can be exposed in future updates after validation and UI/category mapping.

The following waste categories have been end-to-end verified with live webcam scanning and direct image uploads:

| # | Verified Waste Type | Model Label | Waste Category | Recommended Bin | Eco Points | Guidance Summary |
|---|---|---|---|---|---|---|
| 1 | **Plastic Bottle** | `bottles` | `DRY_WASTE` | **Blue Bin** | `+10` | Empty any remaining liquid, rinse lightly, crush, and place in the blue recyclable dry waste bin. |
| 2 | **Cardboard Box / Packaging** | `cardboard` | `RECYCLABLE_WASTE` | **Blue Bin** | `+5` | Flatten cardboard, keep clean and dry, and place in the blue recyclable paper/dry waste bin. |
| 3 | **Plastic Wrapper / Packaging** | `plastics` | `DRY_WASTE` | **Blue Bin** | `+10` | Ensure free of food residue and dispose with dry recyclable packaging in the blue bin. |
| 4 | **Fruit Scrap / Organic Waste** | `apples`, `bananas`, `peels` | `WET_WASTE` | **Green Bin** | `+5` | Compostable organic food waste. Place directly into the green wet waste or compost bin. |
| 5 | **Tissue Paper / Napkin** | `tissues` | `DRY_WASTE` | **Blue Bin** | `+5` | Dry tissue paper and clean napkins can be placed in dry waste. Soiled items follow sanitary rules. |

### Additional Available Model Classes
The underlying model repository also recognizes the following classes, which are mapped in the service layer:
- `cans`: Metal & Aluminium Cans (`RECYCLABLE_WASTE` &rarr; Blue Bin, `+10` pts)
- `cups`: Disposable Beverage Cups (`DRY_WASTE` &rarr; Blue Bin, `+10` pts)
- `eggshells`: Mineral-rich compostable waste (`WET_WASTE` &rarr; Green Bin, `+5` pts)
- `generalcompost`: Mixed food & organic leftovers (`WET_WASTE` &rarr; Green Bin, `+5` pts)
- `mixers`: Wooden beverage stirrers (`DRY_WASTE` &rarr; Blue Bin, `+5` pts)
- `plasticbags`: Polythene carry bags & film (`DRY_WASTE` &rarr; Blue Bin, `+10` pts)

---

## Future Expansion

The application architecture is modular and future-ready. Additional waste streams and finer-grained classifications can be added without modifying the core frontend layout.

Future expansions can incorporate:
- **E-Waste Special Handling**: Batteries, small electronics, cables, chargers.
- **Glass Recycling**: Glass bottles, jars, cullet with color-specific segregation.
- **Hazardous & Medical Waste**: Sanitary products, paint, household chemicals (Red Bin).
- **Industrial & Textile Waste**: Fabrics, footwear, packaging foam.

### Expansion Workflow
To expose and validate a new class in the system:
1. **Service Metadata**: Add or adjust the class entry in `CLASS_METADATA` within [`backend/services/hf_trash_classifier.py`](file:///Users/priyansh/aamcahl%20project/waste_management/backend/services/hf_trash_classifier.py) (display name, category, recommended bin, disposal guidance, points, emoji).
2. **Confidence Thresholding**: Set minimum confidence limits if required for ambiguous items.
3. **Integration Tests**: Add test assertions in [`backend/test_hf_integration.py`](file:///Users/priyansh/aamcahl%20project/waste_management/backend/test_hf_integration.py).
4. **UI**: The existing frontend dynamically renders whatever item, bin, instructions, and confidence distribution the backend returns—no HTML/CSS refactoring needed.

---

## Features

### 1. AI Waste Detection
- Powered by a fine-tuned ResNet-50 convolutional neural network ([`dvk65/trash-classifier-resnet50`](https://huggingface.co/dvk65/trash-classifier-resnet50)).
- Evaluates real-world items with probability distributions across waste categories.
- Returns top-3 ranked predictions with confidence score breakdowns.

### 2. Dual Input Methods

#### A. Direct Image Upload
- Click **"↑ Or upload a photo"** to select an image from your device.
- Supported formats: **JPEG, JPG, PNG, WEBP** (up to 15 MB).
- Instant in-viewfinder preview within the scanner card (`#uploadedPreview`).
- Two-step flow: Select photo &rarr; Preview in scanner &rarr; Click **"Detect Waste"**.

#### B. Live Camera Scanning
- Click **"◉ Start Camera"** to initialize your device webcam.
- Live video stream embedded with active corner reticles and animated scanline.
- **Viewfinder-aligned center-crop**: Automatically crops the square central region corresponding to the visual viewfinder, ensuring the waste object fills the model's input tensor without distortion.

### 3. Comprehensive Waste Disposal Guidance
- **Detected Item**: Human-friendly label (e.g. *Plastic Bottle*, *Cardboard Box*).
- **Waste Category**: Municipal categorization (`DRY_WASTE`, `WET_WASTE`, `RECYCLABLE_WASTE`).
- **Recommended Bin**: Color-coded bin indication (**Blue Bin** for dry/recyclables, **Green Bin** for wet/organic).
- **Actionable Steps**: Concrete advice (e.g. rinse, crush, remove bottle caps, flatten cardboard).
- **Eco Points & Gamification**: Rewards responsible sorting with animated points pills and progressive plant growth.

### 4. EcoBin AI Chat Assistant
- Conversational waste segregation advisor accessible through the assistant card.
- Backed by Groq API (`POST /chat`) to answer natural language questions about local recycling rules, composting, and hazardous waste disposal.
- Interactive voice speech synthesis integration for spoken responses.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | HTML5, CSS3 (Modern Flexbox/Grid, Responsive, Glassmorphism), Vanilla JavaScript (ES6+, Fetch API, HTML5 Canvas API, MediaDevices API) |
| **Backend API** | Python 3.11, Flask 3.1, Flask-CORS, python-dotenv |
| **Machine Learning & Vision** | ResNet-50 (`dvk65/trash-classifier-resnet50`), TensorFlow / Keras, Hugging Face Hub (`huggingface_hub`), OpenCV (`opencv-python`), Pillow (`PIL`), NumPy |
| **Conversational Assistant** | Groq API (`groq` Python SDK) |
| **Standalone Demo** | Gradio 4.44 (Hugging Face Space interface) |

---

## Project Structure

```text
waste_management/
│
├── backend/
│   ├── app.py                      # Main Flask REST API (routes: /detect-waste, /health, /chat, /)
│   ├── services/
│   │   ├── __init__.py
│   │   └── hf_trash_classifier.py  # Core Hugging Face model service, preprocessing, and routing
│   ├── requirements.txt            # Backend Python dependencies
│   ├── .env.example                # Example environment variables template
│   ├── plastic.jpg                 # Verified reference image (plastic bottle)
│   ├── test_vision.py              # Quick command-line test runner
│   └── test_hf_integration.py      # Automated unit test suite (15 test cases)
│
├── frontend/
│   ├── index.html                  # EcoSort AI main product interface
│   ├── script.js                   # Client application logic (camera, upload, results, chat)
│   └── style.css                   # Responsive layout, animations, badges, result cards
│
├── hf_space_demo/
│   ├── app.py                      # Standalone Gradio 4 Space application & REST API
│   ├── requirements.txt            # Gradio demo dependencies
│   ├── README.md                   # Hugging Face Space metadata & frontmatter
│   └── .gitignore                  # Space local ignore rules
│
├── deploy_space.sh                 # Helper script for Hugging Face Space synchronization
├── .gitignore                      # Comprehensive Git exclusion rules
└── Readme.md                       # Complete project documentation
```

### Key Files Explained
- `frontend/index.html`: The primary product UI. Houses the Assistant column, Waste Scanner card, and Environmental Impact tracker.
- `frontend/script.js`: Handles camera streams, canvas center-cropping, image file staging and preview, API communication, and dynamic result rendering.
- `backend/app.py`: Flask entry point. Exposes `POST /detect-waste` for classification and `POST /chat` for conversational Q&A.
- `backend/services/hf_trash_classifier.py`: Connects to Hugging Face, manages model weights, performs single-pass ResNet preprocessing, and maps raw model indices to municipal bins.
- `hf_space_demo/app.py`: Standalone Gradio application used for isolated model verification and hosting on Hugging Face Spaces.

---

## System Requirements

- **Operating System**:
  - Windows 10 / 11 (64-bit)
  - macOS 12 Monterey, 13 Ventura, 14 Sonoma, 15 Sequoia (Apple Silicon & Intel)
  - Linux (Ubuntu 20.04+, Debian 11+, Fedora 38+)
- **Python Version**:
  - **Recommended**: **Python 3.10** or **Python 3.11** (highest compatibility with TensorFlow 2.16, Keras 3, OpenCV, and Gradio 4).
  - *Note for Python 3.12+*: While pure API calls to remote Hugging Face endpoints function on newer Python versions, direct in-process TensorFlow execution requires Python 3.10–3.11.
- **Git**: Installed and available in PATH.
- **Hardware**: Standard laptop or desktop; webcam required only if using live camera scanning.
- **Disk Space**: ~600 MB free space (for virtual environment and runtime cached model weights).
- **Hugging Face Account**: Free user access token (optional if running via local Space or pre-cached weights).

---

## Windows Installation — Step by Step

Follow this complete guide to set up and run EcoSort AI on Windows.

### Step 1 — Verify Git
Open PowerShell or Command Prompt and check:
```powershell
git --version
```
*If not installed, download and install Git from [git-scm.com](https://git-scm.com/download/win).*

### Step 2 — Verify Python 3.11
Check your installed Python version:
```powershell
python --version
```
*If not installed or if version is incompatible, download **Python 3.11** from [python.org](https://www.python.org/downloads/release/python-3119/). During installation, **ensure you check the box: "Add python.exe to PATH"**.*

### Step 3 — Clone or Open the Repository
```powershell
cd "C:\path\to\your\projects"
git clone https://github.com/dvk65/waste_management.git
cd waste_management
```

### Step 4 — Create and Activate Virtual Environment
```powershell
python -m venv .venv
```
Activate the virtual environment:
- **In PowerShell**:
  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  .\.venv\Scripts\Activate.ps1
  ```
- **In Command Prompt (cmd.exe)**:
  ```cmd
  .venv\Scripts\activate.bat
  ```
*(Your prompt will now display `(.venv)`).*

### Step 5 — Upgrade Pip and Install Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

### Step 6 — Configure Environment Variables
Copy the example environment configuration:
```powershell
copy backend\.env.example backend\.env
```
Open `backend\.env` in Notepad or your code editor:
```powershell
notepad backend\.env
```
Set your Hugging Face User Access Token (read permission):
```dotenv
HUGGINGFACE_API_KEY=hf_YourActualTokenHere
HUGGINGFACE_MODEL=dvk65/trash-classifier-resnet50
DETECTION_BACKEND=huggingface
FLASK_HOST=127.0.0.1
FLASK_PORT=5000
```
*(Get your free token from [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)).*

### Step 7 — Run Automated Tests
Verify that all unit tests and service mappings pass:
```powershell
cd backend
python -m unittest test_hf_integration.py
cd ..
```
*Expected output: `Ran 15 tests in 0.0xxs ... OK`.*

### Step 8 — Start the Backend Server
```powershell
python backend/app.py
```
You will see:
```text
 * Running on http://127.0.0.1:5000
 * Starting EcoSort AI server on http://127.0.0.1:5000 (debug=True)
```
Leave this terminal window open.

### Step 9 — Open the EcoSort AI Frontend
Open a new browser window or tab and open the frontend file:
- Simply double-click `frontend\index.html` in File Explorer, or
- Run in PowerShell:
  ```powershell
  Start-Process "frontend\index.html"
  ```

---

## macOS & Linux Installation — Step by Step

### Step 1 — Check Python and Git
```bash
git --version
python3 --version
```

### Step 2 — Create and Activate Virtual Environment
From the root repository folder:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3 — Install Dependencies
```bash
pip install --upgrade pip
pip install -r backend/requirements.txt
```

### Step 4 — Configure Environment
```bash
cp backend/.env.example backend/.env
```
Edit `backend/.env` with your preferred editor and insert your `HUGGINGFACE_API_KEY`.

### Step 5 — Verify Unit Tests
```bash
cd backend
python3 -m unittest test_hf_integration.py
cd ..
```

### Step 6 — Start the Flask Backend Server
```bash
python3 backend/app.py
```
Backend is now live at `http://127.0.0.1:5000`.

### Step 7 — Open the Frontend
In another terminal or directly in your browser:
```bash
# macOS:
open frontend/index.html

# Linux:
xdg-open frontend/index.html
```

---

## How to Test the Application

### Test Walkthrough 1: Image Upload (Recommended, No Webcam Needed)
1. Open `frontend/index.html` in your browser.
2. In section **02 WASTE SCANNER**, locate **"↑ Or upload a photo"**.
3. Select the provided test sample: `backend/plastic.jpg` (or any cardboard/wrapper photo).
4. Observe the photo instantly previewed in the scanner frame with `PHOTO READY` status.
5. Click **"⌕ Detect Waste"**.
6. **Expected Result**:
   - Status updates: *"Preprocessing image..."* &rarr; *"Sending to Hugging Face ResNet-50..."*.
   - Result card renders:
     - **Item**: Plastic Bottle
     - **Category**: `DRY WASTE`
     - **Recommended Bin**: `BLUE BIN`
     - **Confidence**: `100%`
     - **Disposal Advice**: *"Empty any remaining liquid, rinse lightly, crush, and place in the blue recyclable dry waste bin."*
     - **Eco Points**: `+10 points`
   - Dustbin character speaks disposal instructions.
   - Environmental Impact score increments and plant grows.

### Test Walkthrough 2: Live Camera Scanning
1. Ensure your browser has permission to access the webcam.
2. Click **"◉ Start Camera"**.
3. Point your camera at a waste item (plastic bottle, cardboard box, napkin).
4. Click **"⌕ Detect Waste"**.
5. The center square of the camera viewfinder is captured, encoded, sent to the API, and classified.
6. Click **"■ Stop Camera"** to turn off the webcam feed.

### Test Walkthrough 3: AI Assistant Conversation
1. In section **01 AI ASSISTANT**, click **"Talk to EcoSort"** or press <kbd>SPACE</kbd>.
2. Ask any disposal question (e.g. *"How do I recycle aerosol cans?"* or *"Can greasy pizza boxes be composted?"*).
3. The Groq-powered assistant answers with concise, actionable recycling instructions.

---

## API Reference

### 1. Waste Detection
```http
POST /detect-waste HTTP/1.1
Host: 127.0.0.1:5000
Content-Type: multipart/form-data; boundary=----Boundary
```

#### Request Parameters
| Field | Type | Required | Description |
|---|---|---|---|
| `image` | Binary File | **Yes** | Image file (JPEG, JPG, PNG, WEBP) |
| `backend` | String | No | `huggingface` (default) or `groq` |

#### Successful Response (`200 OK`)
```json
{
  "success": true,
  "detected_item": "Plastic Bottle",
  "waste_category": "DRY_WASTE",
  "recommended_bin": "BLUE_BIN",
  "confidence": 1.0,
  "disposal_instruction": "Empty any remaining liquid, rinse lightly, crush, and place in the blue recyclable dry waste bin.",
  "emoji": "🍾",
  "points": 10,
  "category": "Plastic",
  "bin": "RECYCLABLE / DRY WASTE",
  "top_predictions": [
    {
      "display_name": "Plastic Bottle",
      "raw_label": "bottles",
      "resolved_class": "bottles",
      "waste_category": "DRY_WASTE",
      "recommended_bin": "BLUE_BIN",
      "score": 1.0
    },
    {
      "display_name": "Plastic Wrapper / Packaging",
      "raw_label": "plastics",
      "resolved_class": "plastics",
      "waste_category": "DRY_WASTE",
      "recommended_bin": "BLUE_BIN",
      "score": 0.0
    },
    {
      "display_name": "Cardboard Box / Packaging",
      "raw_label": "cardboard",
      "resolved_class": "cardboard",
      "waste_category": "RECYCLABLE_WASTE",
      "recommended_bin": "BLUE_BIN",
      "score": 0.0
    }
  ],
  "model_info": {
    "name": "dvk65/trash-classifier-resnet50",
    "architecture": "ResNet-50",
    "provider": "Hugging Face Space (dvk65/trash-classifier-resnet50)",
    "huggingface_url": "https://huggingface.co/dvk65/trash-classifier-resnet50"
  }
}
```

### 2. Health & Diagnostic Check
```http
GET /health HTTP/1.1
Host: 127.0.0.1:5000
```
#### Response (`200 OK`)
```json
{
  "status": "healthy",
  "detection_backend": "huggingface",
  "model": {
    "configured": true,
    "name": "dvk65/trash-classifier-resnet50",
    "provider": "Hugging Face",
    "link": "https://huggingface.co/dvk65/trash-classifier-resnet50",
    "has_api_key": true
  },
  "chat": {
    "configured": true,
    "provider": "Groq"
  }
}
```

### 3. Assistant Chat
```http
POST /chat HTTP/1.1
Host: 127.0.0.1:5000
Content-Type: application/json

{
  "message": "Where should I throw broken glass?"
}
```

---

## Troubleshooting & Common Questions

### Q: In PowerShell, I get `PSSecurityException: File cannot be loaded because running scripts is disabled`
**A:** Run PowerShell as Administrator or execute this command in your current session to allow local virtual environment activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
Then re-run: `.\.venv\Scripts\Activate.ps1`.

### Q: On macOS, I get `Address already in use` on port 5000
**A:** macOS AirPlay Receiver listens on port 5000 by default. Either:
- Turn off AirPlay Receiver: **System Settings &rarr; General &rarr; AirDrop & AirPlay &rarr; disable AirPlay Receiver**, or
- Change the port in `backend/.env` to `FLASK_PORT=5001`, and update the fetch URL in `frontend/script.js`.

### Q: The camera preview displays "NO SIGNAL" or declines permission
**A:** Browsers block camera access on untrusted insecure origins. Opening `file:///.../frontend/index.html` works in Chrome and Edge, or serve it via a local static server:
```bash
python -m http.server 8000 --directory frontend
```
Then visit `http://127.0.0.1:8000`.

### Q: I get `Hugging Face permission error (403)`
**A:** Your Hugging Face user access token lacks inference provider permissions.
1. Go to [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens).
2. Create a new token. Under **Permissions**, select **"Make calls to Inference Providers"** or create a standard **"Read"** token.
3. Paste the new token into `backend/.env` as `HUGGINGFACE_API_KEY`.

### Q: Do I need a GPU to run the model?
**A:** No. The ResNet-50 inference pipeline is lightweight and runs with sub-second latency on standard modern CPUs.

---

## License & Attribution
- **Application Code**: Developed for EcoSort AI.
- **Model**: [`dvk65/trash-classifier-resnet50`](https://huggingface.co/dvk65/trash-classifier-resnet50) fine-tuned on the `dvk65/TrashTypes` dataset.
