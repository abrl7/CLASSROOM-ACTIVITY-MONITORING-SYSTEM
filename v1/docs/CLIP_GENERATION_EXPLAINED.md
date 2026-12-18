# Understanding Clip Generation - Detailed Explanation

## Quick Answer

**Number of Frames per Clip:** FIXED at 16 frames (configured in `config.yaml`)

**Number of Clips per Video:** VARIABLE, depends on:
1. Whether it's training, validation, or test set
2. Total number of videos in the class
3. Target clips per class (300 for training)

---

## Part 1: Number of Frames per Clip (FIXED)

### Configuration
```yaml
# From config.yaml
model:
  sequence_length: 16  # ← This determines frames per clip
```

### Why 16 Frames?

**1. Temporal Context:**
- At 30 FPS, 16 frames = 0.53 seconds
- Enough time to capture most behaviors:
  - Hand raising: ~0.5 seconds
  - Writing motion: ~0.5 seconds
  - Eating motion: ~0.5-1 second

**2. Computational Efficiency:**
- 16 frames fits in GPU memory
- Faster training than 32 or 64 frames
- Standard in video action recognition

**3. Model Architecture:**
- R2Plus1D is designed for 16-frame inputs
- Pre-trained on Kinetics-400 with 16 frames
- Changing this requires retraining from scratch

### Example
```
Video has 300 frames at 30 FPS (10 seconds)
↓
Each clip = 16 consecutive frames
↓
Possible clips:
- Clip 1: frames 0-15
- Clip 2: frames 1-16
- Clip 3: frames 2-17
- ...
- Clip 285: frames 284-299
↓
Total possible clips = 300 - 16 + 1 = 285 clips
```

**Key Point:** The number of frames per clip is ALWAYS 16, never changes.

---

## Part 2: Number of Clips per Video (VARIABLE)

This is where it gets interesting! The number of clips extracted from each video depends on several factors.

### Configuration
```yaml
# From config.yaml
dataset:
  target_clips_per_class: 300  # Target for TRAINING set
  val_split: 0.2               # 20% of videos for validation
  test_split: 0.1              # 10% of videos for test
```

### Formula for Clips per Video

```python
# TRAINING SET
clips_per_video = target_clips_per_class / number_of_training_videos
clips_per_video = 300 / num_train_videos

# VALIDATION/TEST SET
clips_per_video = max(50, num_videos * 5) / num_videos
clips_per_video = max(50 / num_videos, 5)
```

Let me break this down with concrete examples.

---

## Detailed Example: Class with 100 Videos

### Step 1: Split Videos into Train/Val/Test

```
Total videos: 100
↓
Test split (10%):  10 videos
Val split (20%):   20 videos
Train split (70%): 70 videos
```

### Step 2: Calculate Clips per Video

**TRAINING SET (70 videos):**
```python
target_clips = 300  # From config
num_train_videos = 70

clips_per_video = 300 / 70 = 4.28 ≈ 4 clips per video
```

**VALIDATION SET (20 videos):**
```python
clips_needed = max(50, 20 * 5) = max(50, 100) = 100 clips
clips_per_video = 100 / 20 = 5 clips per video
```

**TEST SET (10 videos):**
```python
clips_needed = max(50, 10 * 5) = max(50, 50) = 50 clips
clips_per_video = 50 / 10 = 5 clips per video
```

### Step 3: Total Clips Generated

```
Training:   70 videos × 4 clips = 280 clips
Validation: 20 videos × 5 clips = 100 clips
Test:       10 videos × 5 clips = 50 clips
────────────────────────────────────────
TOTAL:                           430 clips
```

---

## Example 2: Class with 30 Videos (Smaller Dataset)

### Step 1: Split Videos
```
Total videos: 30
↓
Test split (10%):  3 videos
Val split (20%):   6 videos
Train split (70%): 21 videos
```

### Step 2: Calculate Clips per Video

**TRAINING SET (21 videos):**
```python
clips_per_video = 300 / 21 = 14.28 ≈ 14 clips per video
```

**VALIDATION SET (6 videos):**
```python
clips_needed = max(50, 6 * 5) = max(50, 30) = 50 clips
clips_per_video = 50 / 6 = 8.33 ≈ 8 clips per video
```

**TEST SET (3 videos):**
```python
clips_needed = max(50, 3 * 5) = max(50, 15) = 50 clips
clips_per_video = 50 / 3 = 16.66 ≈ 16 clips per video
```

### Step 3: Total Clips Generated
```
Training:   21 videos × 14 clips = 294 clips
Validation:  6 videos ×  8 clips =  48 clips
Test:        3 videos × 16 clips =  48 clips
────────────────────────────────────────
TOTAL:                            390 clips
```

---

## How Clips are Sampled from a Video

Now that we know HOW MANY clips to extract, let's see HOW they're extracted.

### Training Set: Regional Sampling (Diverse Clips)

**Goal:** Get diverse clips from different parts of the video

**Method:** Divide video into regions, sample randomly from each region

```python
def sample_clips_robust(frames, class_idx, is_train=True, clips_needed=4):
    num_frames = len(frames)  # e.g., 300 frames
    seq_len = 16
    
    if is_train:
        max_start = num_frames - seq_len  # 300 - 16 = 284
        region_size = max_start // clips_needed  # 284 / 4 = 71
        
        clips = []
        for i in range(clips_needed):  # 4 clips
            # Define region for this clip
            region_start = i * region_size  # 0, 71, 142, 213
            region_end = region_start + region_size  # 71, 142, 213, 284
            
            # Random start within this region
            start_idx = random.randint(region_start, region_end)
            
            # Extract 16 frames
            clip = frames[start_idx:start_idx + 16]
            clips.append(clip)
        
        return clips
```

**Visual Example:**
```
Video: 300 frames (10 seconds at 30 FPS)
Need: 4 clips

Divide into 4 regions:
┌─────────┬─────────┬─────────┬─────────┐
│ Region 1│ Region 2│ Region 3│ Region 4│
│ 0-71    │ 71-142  │ 142-213 │ 213-284 │
└─────────┴─────────┴─────────┴─────────┘

Clip 1: Random start in [0, 71]     → e.g., frame 35-50
Clip 2: Random start in [71, 142]   → e.g., frame 100-115
Clip 3: Random start in [142, 213]  → e.g., frame 180-195
Clip 4: Random start in [213, 284]  → e.g., frame 250-265
```

**Why Regional Sampling?**
- Ensures temporal diversity
- Covers entire video duration
- Prevents sampling only from beginning or end
- Each clip shows different part of the behavior

### Validation/Test Set: Uniform Sampling (Consistent Clips)

**Goal:** Get consistent clips for reliable evaluation

**Method:** Sample from fixed positions (beginning, middle, end)

```python
def sample_clips_robust(frames, class_idx, is_train=False, clips_needed=3):
    num_frames = len(frames)  # e.g., 300 frames
    seq_len = 16
    
    if not is_train:
        max_start = num_frames - seq_len  # 300 - 16 = 284
        
        # Fixed positions
        starts = np.linspace(0, max_start, min(3, max_start + 1), dtype=int)
        # [0, 142, 284] for 3 clips
        
        clips = []
        for start_idx in starts:
            clip = frames[start_idx:start_idx + 16]
            clips.append(clip)
        
        return clips
```

**Visual Example:**
```
Video: 300 frames (10 seconds at 30 FPS)
Need: 3 clips

Fixed positions:
┌──────────────┬──────────────┬──────────────┐
│   Beginning  │    Middle    │     End      │
│   Frame 0    │   Frame 142  │   Frame 284  │
└──────────────┴──────────────┴──────────────┘

Clip 1: frames 0-15     (beginning)
Clip 2: frames 142-157  (middle)
Clip 3: frames 284-299  (end)
```

**Why Uniform Sampling?**
- Consistent evaluation across epochs
- Same clips every time → reproducible results
- Covers entire video duration
- Reduces variance in validation metrics

---

## Complete Example: Processing One Video

Let's trace through a complete example.

### Scenario
- **Video:** "student_writing_01.mp4"
- **Class:** Writing
- **Original:** 60 FPS, 600 frames (10 seconds)
- **Split:** Training set
- **Clips needed:** 10 clips per video

### Step 1: Extract and Normalize Frames
```
Original: 600 frames at 60 FPS
↓ Normalize to 30 FPS (take every 2nd frame)
Result: 300 frames at 30 FPS
```

### Step 2: Preprocess Each Frame
```
For each of 300 frames:
  1. Center crop to square
  2. Resize to 112×112
  3. Convert BGR → RGB
```

### Step 3: Sample 10 Clips (Regional Sampling)
```
300 frames available
Need 16 frames per clip
Max start index = 300 - 16 = 284

Divide into 10 regions:
Region size = 284 / 10 = 28.4 ≈ 28 frames per region

Region 1:  [0, 28]     → Random start: 15  → Clip: frames 15-30
Region 2:  [28, 56]    → Random start: 40  → Clip: frames 40-55
Region 3:  [56, 84]    → Random start: 70  → Clip: frames 70-85
Region 4:  [84, 112]   → Random start: 95  → Clip: frames 95-110
Region 5:  [112, 140]  → Random start: 125 → Clip: frames 125-140
Region 6:  [140, 168]  → Random start: 155 → Clip: frames 155-170
Region 7:  [168, 196]  → Random start: 180 → Clip: frames 180-195
Region 8:  [196, 224]  → Random start: 210 → Clip: frames 210-225
Region 9:  [224, 252]  → Random start: 240 → Clip: frames 240-255
Region 10: [252, 284]  → Random start: 270 → Clip: frames 270-285
```

### Step 4: Apply Spatial Augmentation (Training Only)
```
For each of 10 clips:
  - 30% chance: Horizontal flip
  - 50% chance: Random scale and crop
```

### Step 5: Save Clips
```
10 clips saved:
- Each clip: (16, 112, 112, 3) shape
- Label: "writing" (class index 6)
- Saved to: data/processed/train/chunk_XXX.npz
```

---

## Why This Strategy?

### Training Set: Many Clips per Video
**Reason:** Data augmentation
- More clips = more training data
- Helps model generalize
- Prevents overfitting
- Each clip shows different temporal segment

**Example:**
- 70 training videos × 4 clips = 280 training samples
- Without clipping: only 70 samples (too few!)

### Validation/Test Set: Fewer Clips per Video
**Reason:** Consistent evaluation
- Fixed positions ensure reproducibility
- Same clips evaluated every epoch
- Reduces variance in metrics
- Faster evaluation

**Example:**
- 20 validation videos × 5 clips = 100 validation samples
- Enough for reliable evaluation
- Not too many (evaluation would be slow)

---

## Summary Table

| Aspect | Training | Validation | Test |
|--------|----------|------------|------|
| **Frames per clip** | 16 (fixed) | 16 (fixed) | 16 (fixed) |
| **Target clips per class** | 300 | 50-100 | 50 |
| **Clips per video** | 300 / num_videos | max(50, num_videos×5) / num_videos | max(50, num_videos×5) / num_videos |
| **Sampling method** | Regional (random) | Uniform (fixed) | Uniform (fixed) |
| **Augmentation** | Yes | No | No |
| **Purpose** | Learn diverse patterns | Consistent evaluation | Final testing |

---

## Key Takeaways

1. **Frames per clip = 16** (ALWAYS, configured in config.yaml)

2. **Clips per video = VARIABLE**
   - Training: Depends on total videos (target 300 clips per class)
   - Validation/Test: Minimum 5 clips per video

3. **Sampling strategy differs:**
   - Training: Regional sampling (diverse, random)
   - Val/Test: Uniform sampling (consistent, fixed)

4. **Why clip videos?**
   - Increases dataset size (data augmentation)
   - Provides temporal diversity
   - Enables batch processing
   - Standard practice in video understanding

5. **Trade-off:**
   - More clips per video = more data, longer training
   - Fewer clips per video = less data, faster training
   - 300 clips per class is a good balance

---

## Practical Example: Your Dataset

Let's say you have this dataset:

```
Arguing:              50 videos
Eating_in_classroom:  45 videos
HandRaise:            55 videos
Holding_Mobile_Phone: 48 videos
Reading_Book:         52 videos
Sitting_on_Desk:      51 videos
Writting_on_Textbook: 49 videos
```

### After Splitting (70/20/10):

| Class | Total | Train | Val | Test |
|-------|-------|-------|-----|------|
| Arguing | 50 | 35 | 10 | 5 |
| Eating | 45 | 31 | 9 | 5 |
| HandRaise | 55 | 38 | 11 | 6 |
| Using Phone | 48 | 33 | 10 | 5 |
| Reading | 52 | 36 | 10 | 6 |
| Sitting | 51 | 35 | 10 | 6 |
| Writing | 49 | 34 | 10 | 5 |

### Clips per Video:

| Class | Train Clips/Video | Val Clips/Video | Test Clips/Video |
|-------|-------------------|-----------------|------------------|
| Arguing | 300/35 ≈ 9 | 50/10 = 5 | 50/5 = 10 |
| Eating | 300/31 ≈ 10 | 50/9 ≈ 6 | 50/5 = 10 |
| HandRaise | 300/38 ≈ 8 | 50/11 ≈ 5 | 50/6 ≈ 8 |
| Using Phone | 300/33 ≈ 9 | 50/10 = 5 | 50/5 = 10 |
| Reading | 300/36 ≈ 8 | 50/10 = 5 | 50/6 ≈ 8 |
| Sitting | 300/35 ≈ 9 | 50/10 = 5 | 50/6 ≈ 8 |
| Writing | 300/34 ≈ 9 | 50/10 = 5 | 50/5 = 10 |

### Total Clips Generated:

```
Training:   ~300 clips × 7 classes = ~2,100 clips
Validation: ~50 clips × 7 classes  = ~350 clips
Test:       ~50 clips × 7 classes  = ~350 clips
──────────────────────────────────────────────
TOTAL:                              ~2,800 clips
```

Each clip is 16 frames, so:
- Total frames processed: 2,800 × 16 = 44,800 frames
- Storage: ~2,800 × 16 × 112 × 112 × 3 bytes ≈ 1.5 GB (compressed)

---

**END OF EXPLANATION**

Hope this clarifies how clip generation works! The key is:
- **16 frames per clip** (fixed by model architecture)
- **Variable clips per video** (depends on dataset size and split)
- **Different sampling for train vs val/test** (random vs fixed)
