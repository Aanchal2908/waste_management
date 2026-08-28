---
title: EcoSort AI - ResNet50 Trash Classifier
emoji: ♻️
colorFrom: green
colorTo: emerald
sdk: gradio
sdk_version: 4.44.1
app_file: app.py
pinned: false
license: mit
short_description: Real-time 13-class waste classifier using dvk65/trash-classifier-resnet50
---

# EcoSort AI - ResNet50 Waste Classifier Demo

Live interactive demo and REST API for the Hugging Face model [dvk65/trash-classifier-resnet50](https://huggingface.co/dvk65/trash-classifier-resnet50).

### Features
- **Model**: ResNet-50 fine-tuned on `dvk65/TrashTypes`
- **13 Classes**: Apples, Bananas, Bottles, Cans, Cardboard, Cups, Eggshells, General Compost, Mixers, Peels, Plastic Bags, Plastics, Tissues.
- **EcoSort Integration**: Automatic bin mapping (Green Bin for organic/wet, Blue Bin for dry/recyclable) with disposal instructions and eco-points.
- **API Endpoint**: Usable via Gradio Client or HTTP POST to `/predict`.
