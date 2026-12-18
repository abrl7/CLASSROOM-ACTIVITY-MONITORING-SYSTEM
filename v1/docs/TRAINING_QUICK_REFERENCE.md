# Training Quick Reference - Behavior Detection Model

## 🎯 Quick Overview

**Model:** R2Plus1D_18 (3D CNN for video understanding)  
**Task:** Classify 7 classroom behaviors from 16-frame video clips  
**Dataset:** EduNet Classroom Behavior Dataset  
**Training Time:** 12-15 hours (GPU) | 30-40 hours (CPU)  
**Final Accuracy:** ~80-82% F1 Score

---

## 📊 Data Pipeline (5 Steps)

### Step 1: Video → Frames
```
Raw Video (any FPS, any size)
    ↓ Extract all frames
    ↓ Normalize to 30 FPS
    ↓ Center crop to square
    ↓ Resize to 112×112
    ↓ Convert BGR → RGB
Preprocessed Frames (RGB, 112×112, 30 FPS)
```

### Step 2: Frames → Clips
```
Preprocessed Frames (e.g., 300 frames)
    ↓ Sample 16 consecutive frames
    ↓ Training: Random regions (diverse)
    ↓ Val/Test: Uniform (beginning, middle, end)
16-Frame Clips (16, 112, 112, 3)
```

### Step 3: Augmentation (Training Only)
```
Original Clip
    ↓ Quality degradation (20%)
    ↓ Gaussian noise (20%)
    ↓ Blur (10%)
    ↓ JPEG compression (30%)
    ↓ Color jitter (always)
    ↓ Horizontal flip (30%)
    ↓ Random scale/crop (50%)
Augmented Clip
```

### Step 4: Batch Formation
```
Individual Clips (16, 112, 112, 3)
    ↓ Stack 32 clips
    ↓ Convert to tensor
    ↓ Normalize to [0, 1]
    ↓ Transpose to (B, C, T, H, W)
Batch (32, 3, 16, 112, 112)
```

### Step 5: Model Input
```
Batch (32, 3, 16, 112, 112)
    ↓ R2Plus1D_18 forward pass
    ↓ 3D convolutions
    ↓ Temporal pooling
    ↓ Classifier head
Predictions (32, 7)
```

---

## 🏗️ Model Architecture

```
INPUT: (Batch, 3, 16, 112, 112)
    ↓
[STEM] Conv3D + BatchNorm + ReLU + MaxPool
    ↓
[LAYER 1] 2 Residual Blocks (64 channels)
    ↓
[LAYER 2] 2 Residual Blocks (128 channels)
    ↓
[LAYER 3] 2 Residual Blocks (256 channels)
    ↓
[LAYER 4] 2 Residual Blocks (512 channels)
    ↓
[AVGPOOL] Adaptive Average Pooling → (512,)
    ↓
[DROPOUT] 50% dropout
    ↓
[FC] Linear(512 → 7)
    ↓
OUTPUT: (Batch, 7) class logits
```

**Total Parameters:** ~2.8M trainable  
**Pre-trained:** Kinetics-400 (400 human actions)

---

## 🎓 Training Strategy (3 Phases)

### Phase 1: Frozen Backbone (Epochs 1-10)
```
✓ Freeze: All layers except FC
✓ Train: Only classifier head (512 → 7)
✓ LR: 0.0001
✓ Goal: Learn classroom-specific features
```

### Phase 2: Partial Unfreeze (Epochs 11-20)
```
✓ Unfreeze: Layer 4 + Layer 3
✓ Train: Deeper layers + classifier
✓ LR: 0.0001
✓ Goal: Adapt high-level features
```

### Phase 3: Full Fine-tune (Epochs 21+)
```
✓ Unfreeze: All layers
✓ Train: Entire network
✓ LR: 0.0001 (reduced by scheduler)
✓ Goal: Behavior-specific features
```

---

## ⚙️ Training Configuration

| Parameter | Value | Purpose |
|-----------|-------|---------|
| **Batch Size** | 32 | Balance speed/memory |
| **Learning Rate** | 0.0001 | Stable convergence |
| **Optimizer** | Adam | Adaptive learning |
| **Loss** | CrossEntropy + Weights | Handle imbalance |
| **Scheduler** | ReduceLROnPlateau | Escape local minima |
| **Gradient Clip** | 1.0 | Prevent explosion |
| **Dropout** | 0.5 | Prevent overfitting |
| **Weight Decay** | 0.05 | L2 regularization |
| **Early Stopping** | 25 epochs patience | Auto-stop |
| **Mixed Precision** | Enabled | 2x speedup |

---

## 📈 Metrics Tracked

### Primary Metrics
- **F1 Score (Weighted):** Main metric for model selection
- **Accuracy:** Overall correctness
- **Precision:** Minimize false positives
- **Recall:** Minimize false negatives

### Per-Class Metrics
- F1, Precision, Recall for each of 7 behaviors
- Confusion matrix (7×7)
- ROC-AUC per class

### Training Health
- Loss gap (val - train)
- F1 variance across classes
- Prediction diversity (unique classes)
- Confidence distribution

---

## 🎨 Augmentation Strategy

### Anti-Cheating Philosophy
**Goal:** Force model to learn MOTION and POSE, not background/colors

| Augmentation | Probability | Purpose |
|--------------|-------------|---------|
| Quality Degradation | 20% | Prevent texture memorization |
| Gaussian Noise | 20% | Destroy fine details |
| Blur | 10% | Force coarse patterns |
| JPEG Compression | 30% | Real-world robustness |
| Brightness | Always | ±30% variation |
| Contrast | Always | ±30% variation |
| Saturation | Always | ±50% variation |
| Hue Shift | Always | ±20% variation |
| Horizontal Flip | 30% | Mirror invariance |
| Random Scale | 50% | 0.7-1.3x zoom |
| Random Crop | 50% | 60-95% of image |
| Random Erase | 2% | Partial occlusion |

---

## 🚨 Cheating Detection

### Warning Signs During Training

**1. Low F1 Variance (<0.01)**
```
❌ Model predicting same class for all samples
→ Increase augmentation
```

**2. Class Dominance (>50%)**
```
❌ One class dominates predictions
→ Check class weights
```

**3. Early High Accuracy (>95% before epoch 15)**
```
⚠️ Possible shortcut learning
→ Monitor closely
```

**4. Limited Diversity (≤2 classes)**
```
❌ Only predicting 1-2 classes
→ Restart with stronger augmentation
```

---

## 📊 Expected Results

### Overall Performance
```
Training F1:    ~88%
Validation F1:  ~82%
Test F1:        ~80%
Test Accuracy:  ~80%
```

### Per-Class Accuracy
```
Hand Raising:   90% ⭐ (easiest)
Sitting:        88%
Writing:        85%
Reading:        82%
Using Phone:    80%
Arguing:        75%
Eating:         70% ⚠️ (hardest)
```

### Training Time
```
GPU (GTX 1060+):  12-15 hours
GPU (RTX 3080):   6-8 hours
CPU:              30-40 hours ❌ (not recommended)
```

---

## 🔧 Troubleshooting

### Problem: Model predicts only 1-2 classes
**Cause:** Shortcut learning  
**Solution:**
- Increase augmentation probabilities
- Check class weights (power=2.0)
- Verify data quality

### Problem: Validation loss increases
**Cause:** Overfitting  
**Solution:**
- Increase dropout (0.5 → 0.6)
- More augmentation
- Reduce model complexity

### Problem: Out of memory
**Cause:** Batch size too large  
**Solution:**
- Reduce batch size (32 → 16 → 8)
- Enable gradient accumulation
- Use smaller model

### Problem: Very slow training
**Cause:** CPU training  
**Solution:**
- Use GPU (CUDA)
- Enable mixed precision (AMP)
- Reduce batch size

### Problem: Low accuracy on "eating"
**Cause:** Class imbalance or subtle motion  
**Solution:**
- Increase class weight power (2.0 → 3.0)
- Collect more eating samples
- Reduce augmentation on eating class

---

## 📁 File Structure

```
project/
├── data/
│   ├── edunet_dataset/          # Raw videos
│   │   ├── Arguing/
│   │   ├── Eating_in_classroom/
│   │   ├── HandRaise/
│   │   ├── Holding_Mobile_Phone/
│   │   ├── Reading_Book/
│   │   ├── Sitting_on_Desk/
│   │   └── Writting_on_Textbook/
│   └── processed/               # Preprocessed clips
│       ├── train/
│       │   ├── chunk_000.npz
│       │   ├── chunk_001.npz
│       │   └── ...
│       ├── val/
│       └── test/
├── models/
│   ├── tdcnn_model.py          # Model architecture
│   └── trained_models/
│       ├── best_behavior_model.pth  # Best model
│       ├── confusion_matrix_test.png
│       └── training_progress.png
├── src/
│   ├── config.yaml             # Configuration
│   ├── data_preprocessor.ipynb # Preprocessing
│   └── model_trainer.ipynb     # Training
```

---

## 🚀 Quick Start Commands

### 1. Preprocess Data
```python
# Run data_preprocessor.ipynb
# Output: data/processed/ with train/val/test chunks
```

### 2. Train Model
```python
# Run model_trainer.ipynb
# Output: models/trained_models/best_behavior_model.pth
```

### 3. Evaluate Model
```python
# Automatically done at end of training
# Output: Confusion matrix, metrics, plots
```

### 4. Use Model for Inference
```python
from models.tdcnn_model import create_model
import torch

# Load model
model = create_model(num_classes=7, device='cuda')
checkpoint = torch.load('models/trained_models/best_behavior_model.pth')
model.load_state_dict(checkpoint['model_state_dict'])
model.eval()

# Predict
with torch.no_grad():
    output = model(video_clip)  # (1, 3, 16, 112, 112)
    prediction = output.argmax(dim=1)
```

---

## 📚 Key Concepts

### What is R2Plus1D?
- **R:** Residual connections (skip connections)
- **2+1D:** Separates 3D conv into 2D spatial + 1D temporal
- **18:** 18 layers deep

### What is Transfer Learning?
- Start with pre-trained weights (Kinetics-400)
- Fine-tune on classroom behaviors
- Faster convergence, better accuracy

### What is Progressive Unfreezing?
- Gradually unfreeze layers during training
- Prevents catastrophic forgetting
- Stable adaptation to new task

### What is Mixed Precision?
- Use FP16 (16-bit) instead of FP32 (32-bit)
- 2x faster, 50% less memory
- Minimal accuracy loss

### What is Early Stopping?
- Stop training when validation stops improving
- Prevents overfitting
- Saves time

---

## 🎯 Success Criteria

✅ **Training converges** (loss decreases)  
✅ **Validation F1 > 80%**  
✅ **All 7 classes predicted** (no shortcut learning)  
✅ **Balanced predictions** (no class dominance)  
✅ **Low overfitting** (val loss - train loss < 0.3)  
✅ **High confidence on correct** (>0.8 average)  
✅ **Confusion matrix shows clear diagonal**  

---

## 📞 Need Help?

**Common Questions:**

Q: Why 16 frames?  
A: Balance between temporal context and computational cost

Q: Why 112×112 resolution?  
A: Standard for 3D CNNs, balances detail and speed

Q: Why 30 FPS?  
A: Standard frame rate, ensures consistency

Q: Why progressive unfreezing?  
A: Prevents catastrophic forgetting, stable training

Q: Why so much augmentation?  
A: Prevents shortcut learning (memorizing background)

Q: Why class weights?  
A: Handles class imbalance (some behaviors rarer)

---

**END OF QUICK REFERENCE**

For detailed explanations, see `MODEL_TRAINING_SUMMARY.md`
