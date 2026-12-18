# Behavior Detection Inference System - Complete Summary

## Overview

This document explains how the trained behavior detection model is used in real-time to detect and classify student behaviors. The system combines three AI technologies:

1. **3D CNN (R2Plus1D)** - Trained model for temporal behavior recognition  
2. **YOLO v8** - Person detection and tracking  
3. **MediaPipe Pose** - Body pose estimation  
4. **YOLO Object Detection** - Detects phones, books in hands

---

## System Architecture

```
VIDEO FRAME
    ↓
[1. PERSON DETECTION] (YOLO + DeepSort)
    ↓
[2. PERSON TRACKING] (Maintain IDs across frames)
    ↓
[3. FRAME PREPROCESSING] (Crop, resize, normalize)
    ↓
[4. BEHAVIOR PREDICTION] (3 parallel methods)
    ├─ CNN Prediction (temporal patterns)
    ├─ Pose Prediction (body keypoints)
    └─ Object Detection (phone, book)
    ↓
[5. PREDICTION FUSION] (Combine all methods)
    ↓
[6. TEMPORAL SMOOTHING] (Stabilize predictions)
    ↓
FINAL BEHAVIOR + CONFIDENCE
```

---

## Component 1: Person Detection and Tracking

### YOLO v8 Person Detector

**Purpose:** Find all persons in each video frame

**Configuration:**
- Model: YOLOv8n (nano - optimized for speed)
- Confidence threshold: 0.6 (60%)
- IoU threshold: 0.5 (NMS)
- Classes: [0] (person only)

**Process:**
```
Input Frame → YOLO Detection → Filter (confidence, area) → Bounding Boxes
```

**Area Filtering:**
- Too small (<2% of frame): False positive
- Too large (>80% of frame): False positive  
- Valid range: 2-80% of frame

### DeepSort Tracker

**Purpose:** Maintain consistent person IDs across frames

**How It Works:**
- IoU Matching: Compares bounding box overlap
- Appearance Features: Uses visual similarity
- ID Assignment: Persistent IDs for tracked persons

**Key Parameters:**
- max_age = 150 frames (5 seconds at 30 FPS)
- n_init = 3 (require 3 detections to confirm)
- max_iou_distance = 0.7
- max_cosine_distance = 0.2

**Example:**
```
Frame N:   Person at (100, 200) → ID = 1
Frame N+1: Person at (105, 205) → IoU = 0.85 → Same ID = 1
Frame N+2: Person at (110, 210) → IoU = 0.82 → Same ID = 1
```

**5-Second Timeout:**
- Person leaves frame → ID kept for 5 seconds
- After 5 seconds → ID released
- Prevents ID accumulation

---

## Component 2: Frame Preprocessing

### Per-Person Preprocessing Steps

**Step 1: Extract Person Region**
```python
person_region = frame[y1:y2, x1:x2]
```

**Step 2: Center Crop to Square**
```python
min_dim = min(height, width)
person_square = center_crop(person_region, min_dim)
```

**Step 3: Resize to 112×112**
```python
person_resized = cv2.resize(person_square, (112, 112))
```

**Step 4: Convert BGR → RGB**
```python
person_rgb = cv2.cvtColor(person_resized, cv2.COLOR_BGR2RGB)
```

**Step 5: Store as uint8**
```python
person_uint8 = person_rgb.astype(np.uint8)
```

### Frame Buffer Management

**Structure:**
```python
frame_buffers = {
    'person_1': [frame1, frame2, ..., frame_n],
    'person_2': [frame1, frame2, ..., frame_m],
}
```

**Growing List:**
- Stores all frames for each person
- Allows uniform sampling
- Matches training behavior

---

## Component 3: CNN Behavior Prediction

### Clip Extraction

**Uniform Sampling (16 frames):**
```python
if len(frames) == 16:
    clip = frames
else:
    # Sample uniformly from 0 to current frame
    indices = np.linspace(0, len(frames)-1, 16, dtype=int)
    clip = [frames[i] for i in indices]
```

**Example:**
```
Buffer: 50 frames
Indices: [0, 3, 6, 10, 13, 16, 20, 23, 26, 30, 33, 36, 40, 43, 46, 50]
```

### Normalization

**Step 1: Convert to [0, 1]**
```python
clip = clip.astype(np.float32) / 255.0
```

**Step 2: ImageNet Normalization**
```python
mean = [0.485, 0.456, 0.406]
std = [0.229, 0.224, 0.225]
clip = (clip - mean) / std
```

**Step 3: Convert to Tensor**
```python
# (T, H, W, C) → (C, T, H, W)
clip = torch.from_numpy(clip).permute(3, 0, 1, 2).unsqueeze(0)
# Shape: (1, 3, 16, 112, 112)
```

### CNN Inference

```python
with torch.no_grad():
    output = model(clip)
    probs = torch.softmax(output, dim=1)
    confidence, pred_idx = torch.max(probs, dim=1)
    behavior = class_names[pred_idx.item()]
```

### Warm-up Period

```python
if len(frames) < 20:  # 0.67 seconds
    return "sitting", 0.0  # Suppress early predictions
```

**Why?**
- Early frames lack temporal context
- Reduces false positives
- 20 frames = 1.25× sequence length

### Class-Specific Thresholds

```python
thresholds = {
    'using_phone': 0.8,    # High (easily confused)
    'arguing': 0.6,
    'eating': 0.6,
    'hand_raising': 0.4,   # Low (very distinct)
    'reading': 0.3,
    'writing': 0.4,
    'sitting': 0.5
}

if confidence < thresholds[behavior]:
    behavior = "sitting"
```

### Eating/Phone Disambiguation

```python
if behavior == 'using_phone' and confidence < 0.75:
    if eating_confidence > confidence * 0.85:
        behavior = 'eating'
```

---

## Component 4: Pose-Based Detection

### MediaPipe Pose

**Output:** 33 body landmarks (x, y, z, visibility)

**Key Landmarks:**
- Nose, ears, shoulders, elbows, wrists, hips

### Pose Rules

**Rule 1: Hand Raising**
```python
if wrist.y < shoulder.y - 0.1 and wrist.y < nose.y:
    behavior = "hand_raising"
    confidence = 0.9
```

**Rule 2: Using Phone (Hand Near Ear)**
```python
if distance(wrist, ear) < 0.15:
    behavior = "using_phone"
    confidence = 0.85
```

**Rule 3: Writing (Hand at Desk)**
```python
if shoulder.y < wrist.y < hip.y:
    behavior = "writing"
    confidence = 0.7
```

**Rule 4: Eating (Hand Near Mouth)**
```python
if distance(wrist, nose) < 0.15:
    behavior = "eating"
    confidence = 0.75
```

**Rule 5: Reading (Head Leaning)**
```python
if nose.y > shoulder.y and hands_down:
    behavior = "reading"
    confidence = 0.65
```

---

## Component 5: Object Detection

### YOLO Object Detection

**Target Objects:**
- Cell phone (COCO class 67)
- Book (COCO class 73)

**Process:**
```python
# Detect objects in person region
results = yolo(person_region, conf=0.3, classes=[67, 73])

# Check if near wrist
if near_wrist(object_center, wrist_positions):
    detected_objects[object_name] = confidence
```

### Temporal Smoothing

```python
# Object must appear in 30% of recent frames
threshold = len(history) * 0.3
smoothed = {obj: count for obj, count in counts.items() 
            if count >= threshold}
```

---

## Component 6: Prediction Fusion

### Hierarchical Priority

**1. Object Detection (Highest)**
```python
if 'cell phone' detected:
    return 'using_phone', 0.95
if 'book' detected:
    return 'reading', 0.90
```

**2. High-Confidence Pose**
```python
if pose == 'hand_raising' and confidence > 0.8:
    return 'hand_raising', confidence
```

**3. Medium-Confidence Pose**
```python
if pose == 'eating' and confidence > 0.7:
    return 'eating', (pose_conf + cnn_conf) / 2
```

**4. CNN (Complex Behaviors)**
```python
if cnn == 'arguing' and confidence > 0.6:
    return 'arguing', confidence
```

**5. Default (Highest Confidence)**
```python
return max(pose, cnn, key=lambda x: x.confidence)
```

### Fusion Examples

**Phone Usage:**
```
CNN: using_phone (0.70)
Pose: using_phone (0.85)
Object: cell phone (0.92)
→ Result: using_phone (0.95) [Object wins]
```

**Hand Raising:**
```
CNN: sitting (0.60)
Pose: hand_raising (0.90)
Object: none
→ Result: hand_raising (0.90) [Pose wins]
```

---

## Component 7: Temporal Smoothing

### Smoothing Algorithm

```python
# Keep last 20 predictions
history.append(current_prediction)

# Count occurrences
counts = count_behaviors(history)

# Get most common
most_common = max(counts, key=counts.get)
agreement = counts[most_common] / len(history)

# Use if strong agreement (>60%)
if agreement > 0.6:
    return most_common, agreement
else:
    return current_prediction, confidence
```

### Example

```
History: [writing×18, sitting×2]
Agreement: 18/20 = 90%
Result: writing (0.90)
```

---

## Complete Pipeline

```
FRAME arrives
↓
YOLO detects persons → DeepSort tracks → Deduplicate
↓
FOR EACH PERSON:
  ↓
  Preprocess (crop, resize, normalize)
  ↓
  Add to frame buffer
  ↓
  CNN prediction (if ≥16 frames)
  ↓
  Pose prediction (MediaPipe)
  ↓
  Object detection (YOLO)
  ↓
  Fusion (hierarchical priority)
  ↓
  Temporal smoothing (20 frames)
  ↓
  Draw on frame
↓
Display annotated frame
```

---

## Performance

**Speed:**
- CPU: 10-15 FPS
- GPU: 25-35 FPS

**Latency:**
- Warm-up: 20 frames (0.67s)
- Per-frame: 30-100ms

**Accuracy:**
- CNN alone: 80-82%
- CNN + Pose: 85-87%
- CNN + Pose + Objects: 88-90%

---

## Key Design Decisions

1. **Growing Frame Buffer** - Matches training, better temporal context
2. **20-Frame Warm-up** - Reduces false positives, ensures context
3. **Class-Specific Thresholds** - Balances precision/recall per class
4. **Hierarchical Fusion** - Combines strengths of each method
5. **Temporal Smoothing** - Reduces jitter, filters false positives
6. **5-Second Timeout** - Balances ID persistence vs. freshness

---

**END OF SUMMARY**

The system achieves 88-90% accuracy by intelligently combining CNN temporal patterns, pose keypoints, and object detection through hierarchical fusion and temporal smoothing.
