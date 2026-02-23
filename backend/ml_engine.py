import torch
from torchvision import models, transforms
from PIL import Image
import io

class VibeExtractor:
    def __init__(self):
        print("Initializing VibeExtractor...")
        # In a real scenario, we would load custom weights here.
        # self.model = models.efficientnet_b0(pretrained=False)
        # self.model.load_state_dict(torch.load("path/to/custom_weights.pth"))
        
        # For this prototype, we'll use a pretrained model to simulate "feature extraction"
        # and just map ImageNet classes to "Vibes" heuristically if needed, 
        # or just return dummy vibes for now until custom weights are provided.
        try:
            print("Loading EfficientNet model...")
            self.model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
            self.model.eval()
            print("EfficientNet loaded!")
        except Exception as e:
            print(f"Warning: Could not load EfficientNet. Running in mock mode. Error: {e}")
            self.model = None

        self.preprocess = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

        # Simple mapping for demo purposes (ImageNet index -> Vibe)
        # 985: 'daisy', 986: 'yellow lady's slipper', etc. 
        # We will just return a mocked vibe for now to ensure the app flow works 
        # because ImageNet classes aren't "vibes" (like 'beach', 'historic').
    
    def extract_vibe(self, image_bytes):
        if not self.model:
            return "unknown"
            
        try:
            img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
            input_tensor = self.preprocess(img)
            input_batch = input_tensor.unsqueeze(0)

            with torch.no_grad():
                output = self.model(input_batch)
            
            # Here we would normally take the top class and map it to our custom labels.
            # Since we don't have the custom dataset trained model, we will mock the return 
            # based on a simple heuristic or random for the demo, OR just return 'Nature' 
            # to prove the pipeline works.
            
            # PROTOTYPE HACK:
            # For the purpose of the demo, let's just return a list of possible vibes 
            # so the user sees something interesting.
            return "Nature" 
        except Exception as e:
            print(f"Error in extraction: {e}")
            return "Error"
