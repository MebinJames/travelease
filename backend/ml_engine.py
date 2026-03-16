import torch
import os
import timm
import io
from PIL import Image
from torchvision import transforms

class VibeExtractor:
    def __init__(self):

        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        model_path = os.path.join(BASE_DIR, "models", "travelease_model.pth")

        # Recreate EXACT training architecture
        self.model = timm.create_model(
            "efficientnet_b0",
            pretrained=False,
            num_classes=6   # MUST match training
        )

        # Load trained weights (state_dict)
        state_dict = torch.load(model_path, map_location="cpu")
        self.model.load_state_dict(state_dict)

        self.model.eval()

        # Image preprocessing (ImageNet normalization)
        self.preprocess = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])

        # IMPORTANT: Order must match training dataset folder order
        self.class_labels = [
            "beach",
            "city",
            "heritage",
            "nature",
            "mountain",
            "adventure"
        ]

    def extract_vibe(self, image_bytes):
        try:
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            input_tensor = self.preprocess(img)
            input_batch = input_tensor.unsqueeze(0)

            with torch.no_grad():
                outputs = self.model(input_batch)
                probs = torch.softmax(outputs, dim=1)
                predicted = torch.argmax(probs, dim=1).item()

                print("Raw logits:", outputs)
                print("Probabilities:", probs)
                print("Predicted class:", predicted)

                return self.class_labels[predicted]

        except Exception as e:
            print("Error in extraction:", e)
            return "unknown"