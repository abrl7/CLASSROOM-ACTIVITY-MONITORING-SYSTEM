# Model Training Summary - Classroom Behavior Detection System

## Overview

This document explains the complete training pipeline for the 3D CNN behavior detection model, from raw video extraction to final model deployment. The system uses R2Plus1D architecture with transfer learning and anti-cheating augmentation strategies.

---

## Table of Contents

1. [Data Preprocessing Pipeline](#data-preprocessing-pipeline)
2. [Model Architecture](#model-architecture)
3. [Training Strategy](#training-strategy)
4. [Augmentation Techniques](#augmentation-techniques)
5. [Training Process](#training-process)
6. [Evaluation Metrics](#evaluation-metrics)

---

## Data Preprocessing Pipeline

### 1. Dataset Structure

**Source Dataset:** EduNet Classroom Behavior Dataset

**Classes (7 behaviors):**
- Arguing
- Eating_in_classroom
- HandRaise
- Holding_Mobile_Phone
- Reading_Book
- Sitting_on_Desk
- Writting_on_Textbook

**Dataset Split:**
- Training: 70% of videos
- Validation: 20% of videos
- Test: 10% of videos

### 2. Video Diagnostics

Before preprocessing, the system performs comprehensive diagnostics:

**a) Video Count Analysis:**
- Counts videos per class
- Detects class imbalance (ratio > 1.5x triggers warning)
- Example: If one class has 300 videos and another has 150, ratio = 2.0x

**b) FPS Variation Detection:**
- Checks frame rates across videos
- Identifies inconsistent FPS (e.g., 24 FPS, 30 FPS, 60 FPS mixed)
- Ensures normalization is needed

**c) Duration Analysis:**
- Measures video lengths (min/max duration per class)
- Ensures sufficient frames for clip extraction

**d) Corruption Detection:**
- Tests if videos can be opened
- Checks for zero frames or invalid FPS
- Removes corrupted videos from processing

### 3. Frame Extraction Process

**Function:** `extract_frames(video_path, config)`

**Step-by-Step Process:**

**Step 1: Load Video**
```python
cap = cv2.VideoCapture(video_path)
fps = cap.get(cv2.CAP_PROP_FPS)
if fps <= 0: fps = 30  # Default fallback
```

**Step 2: Read All Frames**
```python
frames = []
while True:
    ret, frame = cap.read()
    if not ret: break
    frames.append(frame)
```

**Step 3: FPS Normalization to 30 FPS**

```python
target_fps = 30
frame_skip = original_fps / target_fps
# Example: If video is 60 FPS, frame_skip = 2.0 (take every 2nd frame)
# If video is 24 FPS, frame_skip = 0.8 (interpolate frames)
```

**Why Normalize to 30 FPS?**
- Ensures consistent temporal information across all videos
- Prevents model from learning FPS-specific patterns
- Standard frame rate for action recognition

**Step 4: Center Crop to Square**
```python
h, w = frame.shape[:2]
min_dim = min(h, w)
start_x = (w - min_dim) // 2
start_y = (h - min_dim) // 2
frame = frame[start_y:start_y + min_dim, start_x:start_x + min_dim]
```

**Why Center Crop?**
- Removes irrelevant background (walls, ceiling)
- Focuses on central region where students are
- Creates square aspect ratio for consistent processing

**Step 5: Resize to Target Size (112×112)**
```python
frame = cv2.resize(frame, (112, 112), interpolation=cv2.INTER_LINEAR)
```

**Why 112×112?**
- Standard size for 3D CNNs (computational efficiency)
- Balances detail preservation with processing speed
- Matches R2Plus1D pre-training resolution

**Step 6: Color Space Conversion**
```python
frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
```

**Why RGB?**
- PyTorch models expect RGB format
- OpenCV loads as BGR by default

**Output:** List of preprocessed frames (RGB, 112×112, 30 FPS)

### 4. Clip Sampling Strategy

**Function:** `sample_clips_robust(frames, class_idx, is_train, clips_needed, config)`

**Sequence Length:** 16 frames (configurable in config.yaml)

**Training Mode (is_train=True):**

**Goal:** Generate multiple diverse clips per video for data augmentation

**Strategy: Regional Sampling**
```python
# Divide video into regions
max_start = num_frames - seq_len
region_size = max(seq_len, max_start // clips_needed)

# Sample from different regions
for i in range(clips_needed):
    region_start = i * region_size
    region_end = region_start + region_size
    start_idx = random.randint(region_start, region_end)
    clip = frames[start_idx:start_idx + 16]
```

**Example:**
- Video has 300 frames, need 10 clips
- Region size = 300 / 10 = 30 frames
- Clip 1: Random start in frames 0-30
- Clip 2: Random start in frames 30-60
- Clip 3: Random start in frames 60-90
- ... and so on

**Why Regional Sampling?**
- Ensures temporal diversity (clips from different parts of video)
- Prevents sampling only from beginning or end
- Increases effective dataset size

**Validation/Test Mode (is_train=False):**

**Goal:** Consistent evaluation across epochs

**Strategy: Uniform Sampling**
```python
max_start = num_frames - seq_len
starts = np.linspace(0, max_start, min(3, max_start + 1), dtype=int)
# Sample 3 clips: beginning, middle, end
```

**Why Uniform Sampling?**
- Consistent evaluation (same clips every time)
- Covers entire video duration
- Reduces variance in validation metrics

### 5. Spatial Augmentation

**Function:** `spatial_augment_clip(frames, is_train)`

**Applied only during training**

**a) Horizontal Flip (30% probability)**
```python
if random.random() < 0.3:
    frames = [cv2.flip(f, 1) for f in frames]
```
- Mirrors the video left-right
- Preserves behavior (writing with left/right hand)

**b) Random Scale and Crop (50% probability)**
```python
scale = random.uniform(0.8, 1.2)
# If scale > 1.0: Zoom in and crop
# If scale < 1.0: Zoom out and pad
```
- Simulates different camera distances
- Forces model to learn scale-invariant features

### 6. Data Saving

**Function:** `save_chunks(data, split_name, output_dir)`

**Chunking Strategy:**
- Save 100 clips per chunk file
- Prevents memory issues with large datasets
- Enables efficient loading during training

**File Format:** NumPy compressed (.npz)
```python
np.savez_compressed(save_path, x=x_batch, y=y_batch)
# x_batch: (100, 16, 112, 112, 3) - clips
# y_batch: (100,) - labels
```

**Directory Structure:**
```
data/processed/
├── train/
│   ├── chunk_000.npz
│   ├── chunk_001.npz
│   └── ...
├── val/
│   ├── chunk_000.npz
│   └── ...
└── test/
    ├── chunk_000.npz
    └── ...
```

### 7. Target Clips Per Class

**Configuration:** `target_clips_per_class: 300`

**Training Set:**
- Aim for 300 clips per class
- Calculated as: clips_per_video = 300 / num_videos
- Example: 30 videos → 10 clips per video

**Validation/Test Sets:**
- Minimum 50 clips per class
- Or 5 clips per video (whichever is larger)

**Why 300 clips?**
- Balance between quantity and quality
- Sufficient for training without overfitting
- Manageable computational requirements

---

## Model Architecture

### R2Plus1D (Residual 2+1D Convolution)

**File:** `models/tdcnn_model.py`

**Base Architecture:** R2Plus1D_18 (18 layers)

**Key Innovation:** Separates 3D convolution into:
1. **2D Spatial Convolution:** Captures "what" (objects, poses)
2. **1D Temporal Convolution:** Captures "how" (motion patterns)

**Why R2Plus1D?**
- More efficient than full 3D convolution
- Better accuracy than 2D CNN on videos
- Pre-trained on Kinetics-400 (400 human actions)

### Model Structure

```python
class BehaviorR2Plus1D(nn.Module):
    def __init__(self, num_classes=7, pretrained=True, dropout_rate=0.5):
        # Load pre-trained R2Plus1D_18
        self.model = r2plus1d_18(weights=R2Plus1D_18_Weights.DEFAULT)
        
        # Replace classifier head
        num_features = self.model.fc.in_features  # 512
        self.model.fc = nn.Sequential(
            nn.Dropout(p=dropout_rate),  # 0.5 dropout
            nn.Linear(num_features, num_classes)  # 512 → 7
        )
```

**Input Shape:** (Batch, Channels, Frames, Height, Width)
- Example: (32, 3, 16, 112, 112)
- 32 clips, 3 color channels, 16 frames, 112×112 resolution

**Output Shape:** (Batch, Classes)
- Example: (32, 7)
- 32 predictions, 7 class probabilities

### Transfer Learning Strategy

**Phase 1: Frozen Backbone (Epochs 1-10)**
```python
# Freeze all layers except classifier
for name, param in self.model.named_parameters():
    if "fc" not in name:
        param.requires_grad = False
```
- Only train the final classification layer
- Learn classroom-specific features
- Fast convergence

**Phase 2: Partial Unfreezing (Epochs 11-20)**
```python
# Unfreeze layer4 and layer3
model.unfreeze_layers(['layer4', 'layer3'])
```
- Fine-tune deeper layers
- Adapt high-level features to classroom behaviors
- Learning rate: 0.0001

**Phase 3: Full Fine-tuning (Epochs 21+)**
```python
# Unfreeze layer2 and layer1
model.unfreeze_layers(['layer2', 'layer1'])
```
- Fine-tune entire backbone
- Learn behavior-specific low-level features
- Learning rate: 0.0001

**Why Progressive Unfreezing?**
- Prevents catastrophic forgetting
- Stable training (gradual adaptation)
- Better final accuracy

---

## Training Strategy

### Loss Function

**Cross-Entropy Loss with Class Weights**

```python
# Calculate class weights
class_counts = [276, 294, 266, 252, 256, 255, 268]
total = sum(class_counts)
weights = [total / (len(class_counts) * count) for count in class_counts]

# Apply power to amplify minority class importance
class_weights_power = 2.0
weights = [w ** class_weights_power for w in weights]

# Create weighted loss
criterion = nn.CrossEntropyLoss(weight=torch.tensor(weights))
```

**Why Class Weights?**
- Handles class imbalance
- Gives more importance to minority classes
- Power=2.0 amplifies the effect

**Example:**
- Class with 250 samples: weight = 1.2² = 1.44
- Class with 300 samples: weight = 1.0² = 1.00
- Minority class gets 44% more importance

### Optimizer

**Adam Optimizer**
```python
optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.0001,  # Learning rate
    weight_decay=0.05  # L2 regularization
)
```

**Why Adam?**
- Adaptive learning rates per parameter
- Works well with deep networks
- Handles sparse gradients

### Learning Rate Scheduler

**ReduceLROnPlateau**
```python
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
    optimizer,
    mode='max',  # Maximize validation F1
    factor=0.5,  # Reduce LR by 50%
    patience=5,  # Wait 5 epochs
    verbose=True
)
```

**Behavior:**
- If validation F1 doesn't improve for 5 epochs
- Reduce learning rate by half
- Helps escape local minima

### Gradient Clipping

```python
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
```

**Why Clip Gradients?**
- Prevents exploding gradients
- Stabilizes training
- Max norm = 1.0 (standard value)

### Mixed Precision Training (AMP)

```python
scaler = torch.amp.GradScaler('cuda')

with torch.amp.autocast('cuda'):
    outputs = model(videos)
    loss = criterion(outputs, labels)

scaler.scale(loss).backward()
scaler.step(optimizer)
scaler.update()
```

**Benefits:**
- 2x faster training (uses FP16 instead of FP32)
- 50% less GPU memory
- Minimal accuracy loss

### Early Stopping

```python
patience = 25  # Wait 25 epochs
patience_counter = 0

if val_f1 > best_f1:
    best_f1 = val_f1
    patience_counter = 0
    save_model()
else:
    patience_counter += 1
    if patience_counter >= patience:
        stop_training()
```

**Why Early Stopping?**
- Prevents overfitting
- Saves training time
- Automatically finds optimal epoch

---

## Augmentation Techniques

### Philosophy: Anti-Cheating Augmentation

**Goal:** Force model to learn motion and pose, NOT background, colors, or textures

**Strategy:** Balanced augmentation
- Strong enough to prevent shortcut learning
- Weak enough to preserve behavior signals

### 1. Quality Degradation (20% probability)

```python
quality_level = random.choice([0.6, 0.7, 0.8, 0.9])
# Simulate 60-90% quality
```

**Purpose:** Prevent memorization of fine details
**Effect:** Forces learning of motion patterns, not textures

### 2. Gaussian Noise (20% probability)

```python
noise_std = random.uniform(0.01, 0.03)
# Add 1-3% noise to pixel values
```

**Purpose:** Destroy texture memorization
**Effect:** Model must rely on structure, not pixel values

### 3. Blur (10% probability)

```python
kernel_size = random.choice([3, 5])
frame = cv2.GaussianBlur(frame, (kernel_size, kernel_size), 0)
```

**Purpose:** Prevent fine detail memorization
**Effect:** Forces learning of coarse motion patterns

### 4. JPEG Compression (30% probability)

```python
quality = random.randint(50, 80)
# Simulate real-world video compression
```

**Purpose:** Simulate real-world conditions
**Effect:** Model robust to compression artifacts

### 5. Color Jittering

```python
brightness_range = [0.7, 1.3]  # ±30%
contrast_range = [0.7, 1.3]    # ±30%
saturation_range = [0.5, 1.5]  # ±50%
hue_shift = 0.2                # ±20%
```

**Purpose:** Prevent color memorization
**Effect:** Model learns behavior regardless of lighting/colors

### 6. Spatial Augmentation

```python
# Horizontal flip (50%)
# Random rotation (±20°)
# Random scale (0.7-1.3x)
# Random crop (60-95% of image)
```

**Purpose:** Preserve motion/pose learning
**Effect:** Scale and rotation invariance

### 7. Random Erase (2% probability)

```python
erase_scale = [0.05, 0.15]  # Hide 5-15% of image
```

**Purpose:** Prevent reliance on specific regions
**Effect:** Model learns from partial information

**Why Low Probability?**
- Protects critical regions (mouth for eating, hands for writing)
- Reduced from 10% to 2% to preserve behavior signals

---

## Training Process

### Batch Processing

**Batch Size:** 32 clips

**Training Loop (per epoch):**

```python
for videos, labels in train_loader:
    # videos: (32, 3, 16, 112, 112)
    # labels: (32,)
    
    # Forward pass
    outputs = model(videos)  # (32, 7)
    loss = criterion(outputs, labels)
    
    # Backward pass
    optimizer.zero_grad()
    loss.backward()
    
    # Gradient clipping
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    
    # Update weights
    optimizer.step()
    
    # Track predictions
    predictions = outputs.argmax(dim=1)
```

### Validation Loop

```python
model.eval()
with torch.no_grad():
    for videos, labels in val_loader:
        outputs = model(videos)
        loss = criterion(outputs, labels)
        predictions = outputs.argmax(dim=1)
```

**No gradient computation** → Faster, less memory

### Cheating Detection

**During Training, Check for:**

**1. Low F1 Variance**
```python
f1_variance = np.var(per_class_f1_scores)
if f1_variance < 0.01:
    print("CHEATING: Model predicting same class for all!")
```

**2. Class Dominance**
```python
max_pred_ratio = pred_counts.max() / pred_counts.sum()
if max_pred_ratio > 0.5:
    print("CHEATING: One class dominates predictions!")
```

**3. Too High Accuracy Too Early**
```python
if f1_mean > 0.95 and epoch < 15:
    print("SUSPICIOUS: Possible shortcut learning!")
```

**4. Limited Class Diversity**
```python
unique_preds = len(set(predictions))
if unique_preds <= 2:
    print("WARNING: Only predicting 2 classes!")
```

### Model Checkpointing

```python
if val_f1 > best_f1:
    torch.save({
        'epoch': epoch,
        'model_state_dict': model.state_dict(),
        'optimizer_state_dict': optimizer.state_dict(),
        'val_f1': val_f1,
        'config': config
    }, 'models/trained_models/best_behavior_model.pth')
```

**Saves:**
- Model weights
- Optimizer state (for resuming training)
- Best validation F1 score
- Configuration (for reproducibility)

---

## Evaluation Metrics

### Primary Metrics

**1. F1 Score (Weighted Average)**
```python
f1 = f1_score(targets, predictions, average='weighted')
```
- Harmonic mean of precision and recall
- Weighted by class support
- Handles class imbalance

**2. Accuracy**
```python
accuracy = (predictions == targets).mean()
```
- Simple percentage correct
- Can be misleading with imbalanced data

**3. Precision**
```python
precision = TP / (TP + FP)
```
- Of predicted positives, how many are correct?
- Important for minimizing false alarms

**4. Recall**
```python
recall = TP / (TP + FN)
```
- Of actual positives, how many did we find?
- Important for not missing behaviors

### Per-Class Metrics

**Calculated for each of 7 behaviors:**
- Class-specific F1 score
- Class-specific precision
- Class-specific recall
- Class-specific accuracy

**Example Output:**
```
arguing      : F1=0.7500
eating       : F1=0.7000
hand_raising : F1=0.9000
using_phone  : F1=0.8000
reading      : F1=0.8200
sitting      : F1=0.8800
writing      : F1=0.8500
```

### Confusion Matrix

**Shows misclassification patterns:**
```
              Predicted
           W   R   S   H   P   E   A
Actual W  85   3   5   2   3   1   1
       R   4  82   6   1   4   2   1
       S   3   4  88   1   2   1   1
       H   1   1   2  90   3   2   1
       P   2   3   4   2  80   5   4
       E   5   4   6   2   8  70   5
       A   3   2   5   3   6   6  75
```

**Insights:**
- Diagonal = correct predictions
- Off-diagonal = confusions
- Example: "eating" confused with "using_phone" (8 times)

### Confidence Analysis

**Average Confidence Scores:**
```python
max_probs = predictions.max(axis=1)
correct_confidence = max_probs[correct_mask].mean()
incorrect_confidence = max_probs[~correct_mask].mean()
```

**Distribution:**
- >0.9 confidence: 45%
- >0.8 confidence: 70%
- >0.7 confidence: 85%
- >0.5 confidence: 95%

**Ideal:** High confidence on correct, low on incorrect

### ROC-AUC Score

**Per-class ROC-AUC:**
```python
auc_score = roc_auc_score(targets_binary, probabilities)
```

**Interpretation:**
- 1.0 = Perfect classifier
- 0.9-1.0 = Excellent
- 0.8-0.9 = Good
- 0.7-0.8 = Fair
- <0.7 = Poor

### Misclassification Analysis

**Top Confusion Pairs:**
```
eating → using_phone: 8 times
arguing → hand_raising: 6 times
writing → sitting: 5 times
```

**Helps identify:**
- Similar behaviors that need better features
- Data quality issues
- Model weaknesses

---

## Training Configuration Summary

**From config.yaml:**

```yaml
Model:
  - Architecture: R2Plus1D_18
  - Pre-trained: Kinetics-400
  - Input: (3, 16, 112, 112)
  - Output: 7 classes
  - Dropout: 0.5

Training:
  - Epochs: 100 (with early stopping)
  - Batch size: 32
  - Learning rate: 0.0001
  - Weight decay: 0.05
  - Gradient clip: 1.0
  - Patience: 25 epochs
  - Class weights power: 2.0

Data:
  - Target clips per class: 300
  - Sequence length: 16 frames
  - Frame size: 112×112
  - FPS: 30 (normalized)
  - Train/Val/Test: 70/20/10

Augmentation:
  - Quality degradation: 20%
  - Gaussian noise: 20%
  - Blur: 10%
  - JPEG compression: 30%
  - Color jitter: Always
  - Spatial transforms: 50%
  - Random erase: 2%
```

---

## Complete Training Pipeline Flowchart

```
RAW VIDEOS (EduNet Dataset)
    ↓
[1. VIDEO DIAGNOSTICS]
    ├─ Count videos per class
    ├─ Check FPS variation
    ├─ Measure durations
    └─ Detect corrupted files
    ↓
[2. FRAME EXTRACTION]
    ├─ Load video
    ├─ Normalize to 30 FPS
    ├─ Center crop to square
    ├─ Resize to 112×112
    └─ Convert BGR → RGB
    ↓
[3. CLIP SAMPLING]
    ├─ Training: Regional sampling (diverse clips)
    └─ Val/Test: Uniform sampling (consistent)
    ↓
[4. SPATIAL AUGMENTATION] (Training only)
    ├─ Horizontal flip (30%)
    └─ Random scale/crop (50%)
    ↓
[5. SAVE TO DISK]
    ├─ Chunk into 100-clip files
    ├─ Compress with NumPy
    └─ Organize by split (train/val/test)
    ↓
[6. DATA LOADING]
    ├─ Load chunks in batches
    ├─ Apply color augmentation
    ├─ Convert to PyTorch tensors
    └─ Normalize to [0, 1]
    ↓
[7. MODEL TRAINING]
    ├─ Phase 1: Frozen backbone (epochs 1-10)
    ├─ Phase 2: Partial unfreeze (epochs 11-20)
    └─ Phase 3: Full fine-tune (epochs 21+)
    ↓
[8. VALIDATION]
    ├─ Calculate F1, accuracy, precision, recall
    ├─ Check for cheating patterns
    └─ Save best model
    ↓
[9. EARLY STOPPING]
    ├─ Monitor validation F1
    ├─ Wait 25 epochs for improvement
    └─ Stop if no improvement
    ↓
[10. TEST EVALUATION]
    ├─ Load best model
    ├─ Evaluate on test set
    ├─ Generate confusion matrix
    ├─ Analyze misclassifications
    └─ Calculate ROC-AUC
    ↓
TRAINED MODEL (best_behavior_model.pth)
```

---

## Key Takeaways

**1. Data Preprocessing:**
- Normalize FPS to 30 for consistency
- Center crop and resize to 112×112
- Sample 16-frame clips with regional diversity

**2. Model Architecture:**
- R2Plus1D_18 with transfer learning
- Progressive unfreezing (frozen → partial → full)
- Dropout 0.5 to prevent overfitting

**3. Training Strategy:**
- Weighted cross-entropy for class imbalance
- Adam optimizer with ReduceLROnPlateau
- Mixed precision for 2x speedup
- Early stopping with patience=25

**4. Augmentation:**
- Anti-cheating strategy (prevent shortcut learning)
- Quality degradation, noise, blur, compression
- Color jittering and spatial transforms
- Minimal random erase to preserve signals

**5. Evaluation:**
- F1 score as primary metric (handles imbalance)
- Per-class metrics for detailed analysis
- Confusion matrix for error patterns
- Confidence and ROC-AUC for reliability

**6. Cheating Detection:**
- Monitor F1 variance (should be high)
- Check class diversity (should predict all 7)
- Detect early overfitting (suspicious high accuracy)
- Analyze prediction distribution (should be balanced)

---

## Expected Results

**Training Performance:**
- Training F1: ~88%
- Validation F1: ~82%
- Test F1: ~80%

**Per-Class Accuracy:**
- Hand Raising: 90% (easiest)
- Writing: 85%
- Sitting: 88%
- Reading: 82%
- Using Phone: 80%
- Eating: 70% (hardest)
- Arguing: 75%

**Training Time:**
- ~12-15 hours on single GPU (NVIDIA GTX 1060+)
- ~30-40 hours on CPU (not recommended)

**Model Size:**
- ~45 MB (compressed)
- ~512 features before classifier
- ~2.8M trainable parameters

---

## Troubleshooting Common Issues

**Issue 1: Model predicts only 1-2 classes**
- **Cause:** Shortcut learning (memorizing background)
- **Solution:** Increase augmentation, check class weights

**Issue 2: Validation loss increases while training loss decreases**
- **Cause:** Overfitting
- **Solution:** Increase dropout, reduce model complexity, more augmentation

**Issue 3: Very slow training**
- **Cause:** CPU training or large batch size
- **Solution:** Use GPU, reduce batch size, enable mixed precision

**Issue 4: Out of memory errors**
- **Cause:** Batch size too large
- **Solution:** Reduce batch size from 32 to 16 or 8

**Issue 5: Low accuracy on specific class (e.g., eating)**
- **Cause:** Class imbalance or insufficient data
- **Solution:** Increase class weight power, collect more data

---

**END OF TRAINING SUMMARY**

This document provides a complete understanding of how the behavior detection model is trained from raw videos to deployment-ready model.
