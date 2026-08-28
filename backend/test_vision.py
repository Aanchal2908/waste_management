"""
Test Waste Detection Script
Tests image classification via Flask backend using the sample plastic.jpg image.
Supports testing against a running server (http://127.0.0.1:5000) or via in-memory Flask test client.
"""

import sys
import os

sample_image = os.path.join(os.path.dirname(__file__), "plastic.jpg")

if not os.path.exists(sample_image):
    print(f"Error: Sample image '{sample_image}' not found.")
    sys.exit(1)

print(f"Loading sample image: {sample_image}")

# Try live HTTP request first, fallback to Flask test client
try:
    import requests
    print("Testing against running server at http://127.0.0.1:5000/detect-waste...")
    with open(sample_image, "rb") as img:
        response = requests.post(
            "http://127.0.0.1:5000/detect-waste",
            files={"image": img},
            timeout=10,
        )
    print("Status Code:", response.status_code)
    print("Response JSON:")
    print(response.json())

except Exception as err:
    print(f"Live server not reachable ({err}). Using Flask in-memory test client...")
    from app import app
    client = app.test_client()
    with open(sample_image, "rb") as img:
        response = client.post(
            "/detect-waste",
            data={"image": (img, "plastic.jpg")},
            content_type="multipart/form-data",
        )
    print("Status Code:", response.status_code)
    print("Response JSON:")
    print(response.get_json())