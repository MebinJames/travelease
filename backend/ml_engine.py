import torch
import os
import timm
import io
import open_clip
from PIL import Image
from torchvision import transforms


class VibeExtractor:
    def __init__(self):
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        model_path = os.path.join(BASE_DIR, "models", "travelease_model.pth")

        # ---------- CNN MODEL ----------
        self.model = timm.create_model(
            "efficientnet_b0",
            pretrained=False,
            num_classes=6
        )
        state_dict = torch.load(model_path, map_location="cpu")
        self.model.load_state_dict(state_dict)
        self.model.eval()

        # ---------- CLIP MODEL ----------
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        # CLIP weights are downloaded on first run. If that fails (no internet,
        # blocked network at a demo venue) the server must still start, so we
        # fall back to the CNN alone instead of crashing at import time.
        try:
            self.clip_model, _, self.clip_preprocess = open_clip.create_model_and_transforms(
                'ViT-B-32', pretrained='openai'
            )
            self.clip_model.to(self.device)
            self.clip_model.eval()
            print("[OK] CLIP model loaded")
        except Exception as e:
            print(f"[WARNING] CLIP model unavailable ({e}). Using the CNN only for vibes.")
            self.clip_model = None

        # ---------- PREPROCESS ----------
        self.preprocess = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])

        # ---------- LABELS ----------
        self.class_labels = [
            "beach", "city", "heritage",
            "nature", "mountain", "adventure"
        ]

        # ---------- CLIP PROMPTS ----------
        self.vibe_prompts = [
            "a beach with ocean and sand",
            "a busy modern city with buildings",
            "historical temple or heritage monument",
            "green forest or nature landscape",
            "mountains with hiking trails",
            "people doing adventure sports",
            "luxury travel experience",
            "romantic travel destination",
            "nightlife party scene",
            "shopping mall or market",
            "food and restaurant experience"
        ]
        # Short vibe key for each prompt above. These keys must match
        # VIBE_TO_PLACE_TYPES in geo_engine.py, otherwise CLIP vibes are
        # ignored when picking places.
        self.vibe_prompt_keys = [
            "beach", "city", "heritage", "nature", "mountain", "adventure",
            "luxury", "romantic", "nightlife", "shopping", "food",
        ]

    # ---------- CNN MULTI-VIBE ----------
    def _extract_cnn_vibes(self, img, threshold=0.2):
        input_tensor = self.preprocess(img).unsqueeze(0)

        with torch.no_grad():
            outputs = self.model(input_tensor)
            probs = torch.softmax(outputs, dim=1)[0]

        vibes = []
        for i, prob in enumerate(probs):
            if prob.item() >= threshold:
                vibes.append({
                    "vibe": self.class_labels[i],
                    "confidence": float(prob)
                })

        if not vibes:
            idx = torch.argmax(probs).item()
            vibes.append({
                "vibe": self.class_labels[idx],
                "confidence": float(probs[idx])
            })

        return vibes

    # ---------- CLIP ----------
    def _extract_clip_vibes(self, img):
        if self.clip_model is None:
            return []
        image_input = self.clip_preprocess(img).unsqueeze(0).to(self.device)
        text_tokens = open_clip.tokenize(self.vibe_prompts).to(self.device)

        with torch.no_grad():
            image_features = self.clip_model.encode_image(image_input)
            text_features = self.clip_model.encode_text(text_tokens)

            image_features /= image_features.norm(dim=-1, keepdim=True)
            text_features /= text_features.norm(dim=-1, keepdim=True)

            similarity = (image_features @ text_features.T).softmax(dim=-1)

        scores = similarity[0].cpu().numpy()

        results = []
        for i, score in enumerate(scores):
            if score > 0.15:
                results.append({
                    "vibe": self.vibe_prompt_keys[i],
                    "confidence": float(score)
                })

        return results

    # ---------- FINAL FUSION ----------
    def extract_vibes(self, image_bytes):
        try:
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

            cnn_vibes = self._extract_cnn_vibes(img)
            clip_vibes = self._extract_clip_vibes(img)

            combined = {}

            for v in cnn_vibes:
                combined[v["vibe"]] = combined.get(v["vibe"], 0) + v["confidence"]

            for v in clip_vibes:
                combined[v["vibe"]] = combined.get(v["vibe"], 0) + v["confidence"]

            final = [
                {"vibe": k, "confidence": round(v, 3)}
                for k, v in combined.items()
            ]

            final.sort(key=lambda x: x["confidence"], reverse=True)
            return final[:5]

        except Exception as e:
            print("Error:", e)
            return [{"vibe": "unknown", "confidence": 0}]