from pathlib import Path
import json

import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
from ultralytics import YOLO


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"

YOLO_PATH = MODEL_DIR / "yolo_best.pt"
RESNET_PATH = MODEL_DIR / "resnet50_best.pth"
CLASSES_PATH = MODEL_DIR / "resnet50_classes.json"

# CPU or GPU
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Model variables
yolo_model = None
resnet_model = None
resnet_classes = None


# Image preprocessing for ResNet50
transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])


def load_models():
    global yolo_model, resnet_model, resnet_classes

    if yolo_model is not None and resnet_model is not None:
        return

    # Check model files
    for path in [YOLO_PATH, RESNET_PATH, CLASSES_PATH]:
        if not path.exists():
            raise FileNotFoundError(f"Model file not found: {path}")

    # Load YOLOv8
    yolo_model = YOLO(str(YOLO_PATH))

    # Load ResNet50 checkpoint
    checkpoint = torch.load(
        RESNET_PATH,
        map_location=DEVICE,
        weights_only=True
    )

    resnet_model = models.resnet50(weights=None)
    resnet_model.fc = nn.Linear(
        resnet_model.fc.in_features, 10
    )

    resnet_model.load_state_dict(
        checkpoint["model_state_dict"]
    )

    resnet_model.to(DEVICE)
    resnet_model.eval()

    # Load class names
    with open(CLASSES_PATH, "r") as file:
        class_mapping = json.load(file)

    resnet_classes = {
        index: name
        for name, index in class_mapping.items()
    }

    print("YOLOv8 and ResNet50 loaded successfully!")


def classify_crop(crop):
    image_tensor = transform(crop).unsqueeze(0).to(DEVICE)

    with torch.no_grad():
        outputs = resnet_model(image_tensor)
        probabilities = torch.softmax(outputs, dim=1)

        confidence, predicted = torch.max(probabilities, 1)

    class_name = resnet_classes[predicted.item()]

    return {
        "material": class_name,
        "material_confidence": round(confidence.item(), 4)
    }


def analyze_image(image_path: str):

    try:
        load_models()

        image = Image.open(image_path).convert("RGB")

        # YOLOv8 object detection
        results = yolo_model.predict(
            source=str(image_path),
            conf=0.25,
            device=str(DEVICE),
            verbose=False
        )

        detections = []

        for result in results:

            if result.boxes is None:
                continue

            for box in result.boxes:

                # Bounding box coordinates
                x1, y1, x2, y2 = box.xyxy[0].cpu().tolist()

                # YOLO object information
                class_id = int(box.cls[0].item())
                object_name = result.names[class_id]
                object_confidence = float(box.conf[0].item())

                # Crop detected object
                crop = image.crop((
                    max(0, int(x1)),
                    max(0, int(y1)),
                    min(image.width, int(x2)),
                    min(image.height, int(y2))
                ))

                if crop.width == 0 or crop.height == 0:
                    continue

                # ResNet50 material classification
                classification = classify_crop(crop)

                detections.append({
                    "object": object_name,
                    "object_confidence": round(object_confidence, 4),
                    "bbox": [
                        round(x1, 2),
                        round(y1, 2),
                        round(x2, 2),
                        round(y2, 2)
                    ],
                    **classification
                })

        return {
            "configured": True,
            "message": "Image analyzed successfully using YOLOv8 and ResNet50.",
            "detections": detections,
            "device": str(DEVICE)
        }

    except Exception as error:

        print("AI analysis error:", str(error))

        return {
            "configured": False,
            "message": f"AI analysis failed: {str(error)}",
            "detections": []
        }