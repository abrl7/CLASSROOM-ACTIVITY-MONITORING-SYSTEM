import torch
import torch.nn as nn
from torchvision.models.video import r2plus1d_18, R2Plus1D_18_Weights

class BehaviorR2Plus1D(nn.Module):
    def __init__(self, num_classes=7, pretrained=True, dropout_rate=0.5):
        super().__init__()
        
        # Load pretrained model
        weights = R2Plus1D_18_Weights.DEFAULT if pretrained else None
        self.model = r2plus1d_18(weights=weights)
        
        # Replace classifier head with simple architecture
        num_features = self.model.fc.in_features
        self.model.fc = nn.Sequential(
            nn.Dropout(p=dropout_rate),
            nn.Linear(num_features, num_classes)
        )
        
        # Start with frozen backbone
        self.freeze_backbone()

    def freeze_backbone(self):
        """Freeze all layers except the classifier head."""
        for name, param in self.model.named_parameters():
            if "fc" not in name:
                param.requires_grad = False

    def unfreeze_layers(self, layer_names=['layer4', 'layer3']):
        """Progressively unfreeze deeper layers for fine-tuning."""
        print(f"🔓 Unfreezing layers: {layer_names}")
        for name, param in self.model.named_parameters():
            if any(layer in name for layer in layer_names):
                param.requires_grad = True
    
    def unfreeze_single_layer(self, layer_name):
        """Unfreeze a single layer carefully."""
        print(f"🔓 Unfreezing layer: {layer_name}")
        for name, param in self.model.named_parameters():
            if layer_name in name:
                param.requires_grad = True

    def forward(self, x):
        return self.model(x)

def create_model(num_classes=7, device='cuda', dropout_rate=0.5):
    """Factory function to create and initialize model."""
    model = BehaviorR2Plus1D(num_classes=num_classes, dropout_rate=dropout_rate)
    return model.to(device)