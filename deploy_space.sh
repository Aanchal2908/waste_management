#!/usr/bin/env bash
set -e

# ==============================================================================
# Deploy Hugging Face Space for dvk65/trash-classifier-resnet50
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SPACE_DIR="$SCRIPT_DIR/hf_space_demo"
BACKEND_ENV="$SCRIPT_DIR/backend/.env"

export PATH="$HOME/.local/bin:$PATH"

if ! command -v hf &> /dev/null; then
    echo "[INFO] Installing Hugging Face CLI..."
    curl -LsSf https://hf.co/cli/install.sh | bash
fi

# Load token from backend/.env if available
if [ -f "$BACKEND_ENV" ]; then
    HF_TOKEN=$(grep "^HUGGINGFACE_API_KEY=" "$BACKEND_ENV" | cut -d '=' -f2 | tr -d ' "')
    if [ -n "$HF_TOKEN" ]; then
        echo "[INFO] Logging in with HUGGINGFACE_API_KEY from .env..."
        hf auth login --token "$HF_TOKEN"
    fi
fi

# Determine Hugging Face username
HF_USER=$(hf auth whoami 2>/dev/null | grep -o 'user=[^ ]*' | cut -d '=' -f2 || true)
if [ -z "$HF_USER" ]; then
    HF_USER="priyansh063"
fi

SPACE_REPO="$HF_USER/trash-classifier-demo"
echo "========================================================"
echo " Deploying Space: $SPACE_REPO"
echo " Files from:      $SPACE_DIR"
echo "========================================================"

echo "[1/2] Creating Space repository if not existing..."
hf repos create "$SPACE_REPO" --type space --space-sdk gradio --public --exist-ok || true

echo "[2/2] Uploading demo files to Space..."
hf upload "$SPACE_REPO" "$SPACE_DIR" . --repo-type=space

echo ""
echo "========================================================"
echo " Space deployed successfully!"
echo " URL: https://huggingface.co/spaces/$SPACE_REPO"
echo " API: https://${HF_USER}-trash-classifier-demo.hf.space"
echo "========================================================"
