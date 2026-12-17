"""
Inference Frame Visualization Script
Visualizes how frames are processed during live inference on test videos
Run this to see frame preprocessing in action
"""

import cv2
import numpy as np
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.frame_visualization import FrameVisualizer
from src.live_inference_engine import LiveInferenceEngine


def visualize_inference_pipeline(video_path, num_sample_frames=5):
    """
    Visualize the complete inference pipeline on a test video
    Shows frames at each preprocessing stage
    """
    print("\n" + "="*70)
    print("CLASSROOM ACTIVITY MONITORING - FRAME VISUALIZATION")
    print("="*70)
    
    # Initialize visualizer
    visualizer = FrameVisualizer()
    
    # Check if video exists
    if not os.path.exists(video_path):
        print(f"❌ Video not found: {video_path}")
        return
    
    # Get video info
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    print(f"\n📹 Video Information:")
    print(f"   File: {os.path.basename(video_path)}")
    print(f"   Resolution: {width}x{height}")
    print(f"   Total frames: {total_frames}")
    print(f"   FPS: {fps:.2f}")
    print(f"   Duration: {total_frames/fps:.2f}s")
    
    # Print preprocessing info
    visualizer.print_preprocessing_info((height, width))
    
    # Sample frames evenly throughout video
    frame_indices = np.linspace(0, total_frames - 1, num_sample_frames, dtype=int)
    
    print(f"\n📊 Sampling {num_sample_frames} frames for visualization:")
    print(f"   Frame indices: {frame_indices}")
    
    # Extract and visualize frames
    sampled_frames = []
    for frame_num in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = cap.read()
        
        if not ret:
            print(f"   ⚠️  Failed to read frame {frame_num}")
            continue
        
        # Visualize this frame
        result = visualizer.visualize_single_frame(
            frame,
            frame_num,
            output_name=f"inference_{os.path.basename(video_path).split('.')[0]}_frame_{frame_num:04d}"
        )
        
        sampled_frames.append(result['resized'])
        
        print(f"   ✓ Frame {frame_num:4d} ({frame_num/total_frames*100:5.1f}%) - "
              f"Original: {frame.shape[1]}x{frame.shape[0]} -> "
              f"Cropped: {result['crop_info'][2]}x{result['crop_info'][2]} -> "
              f"Resized: 112x112")
    
    cap.release()
    
    # Create frame sequence grid
    if sampled_frames:
        print(f"\n📋 Creating frame sequence grid...")
        grid_path = visualizer.create_frame_sequence_grid(
            sampled_frames,
            sequence_name=f"inference_{os.path.basename(video_path).split('.')[0]}"
        )
        print(f"   ✓ Grid saved: {grid_path}")
    
    print(f"\n✅ Visualization complete!")
    print(f"   Output directory: {visualizer.output_dir}/")
    print(f"   Open the generated images to see frame preprocessing")
    print("\n" + "="*70 + "\n")


def batch_visualize_test_samples(test_dir="test_samples", num_frames_per_video=5):
    """
    Visualize all test videos in a directory
    """
    if not os.path.exists(test_dir):
        print(f"❌ Test directory not found: {test_dir}")
        return
    
    # Find all video files
    video_extensions = ('.mp4', '.avi', '.mov', '.mkv')
    video_files = [f for f in os.listdir(test_dir) 
                   if f.lower().endswith(video_extensions)]
    
    if not video_files:
        print(f"❌ No video files found in {test_dir}")
        return
    
    print(f"\n🎬 Found {len(video_files)} test video(s)")
    
    for idx, video_file in enumerate(video_files, 1):
        video_path = os.path.join(test_dir, video_file)
        print(f"\n[{idx}/{len(video_files)}] Processing: {video_file}")
        visualize_inference_pipeline(video_path, num_sample_frames=num_frames_per_video)


def visualize_with_yolo_detections(video_path, num_frames=3):
    """
    Visualize frames with YOLO person detections and their preprocessing
    Shows how person regions are extracted and cropped
    """
    print("\n" + "="*70)
    print("FRAME VISUALIZATION WITH PERSON DETECTION")
    print("="*70)
    
    if not os.path.exists(video_path):
        print(f"❌ Video not found: {video_path}")
        return
    
    # Initialize
    visualizer = FrameVisualizer()
    engine = LiveInferenceEngine(mode='test_samples')
    
    # Get video info
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    
    print(f"\n📹 Video: {os.path.basename(video_path)}")
    print(f"   Total frames: {total_frames}, FPS: {fps:.2f}")
    
    # Sample frames
    frame_indices = np.linspace(0, total_frames - 1, num_frames, dtype=int)
    
    print(f"\n🔍 Detecting persons and visualizing preprocessing:")
    
    for frame_num in frame_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = cap.read()
        
        if not ret:
            continue
        
        # Detect persons with YOLO
        results = engine.yolo(frame, conf=0.5, verbose=False)
        detections = results[0].boxes
        
        print(f"\n   Frame {frame_num}: Found {len(detections)} person(s)")
        
        # Visualize each detected person
        for person_idx, box in enumerate(detections):
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            
            # Visualize person region preprocessing
            result = visualizer.visualize_person_region(
                frame,
                (x1, y1, x2, y2),
                person_id=frame_num * 100 + person_idx
            )
            
            if result:
                print(f"      ✓ Person {person_idx}: bbox=({x1},{y1},{x2},{y2}) -> {result['output_path']}")
    
    cap.release()
    
    print(f"\n✅ Person detection visualization complete!")
    print(f"   Output directory: {visualizer.output_dir}/")
    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Visualize frame preprocessing in inference pipeline")
    parser.add_argument("--video", type=str, help="Path to specific video file")
    parser.add_argument("--test-dir", type=str, default="test_samples", help="Directory with test videos")
    parser.add_argument("--num-frames", type=int, default=5, help="Number of frames to sample per video")
    parser.add_argument("--with-detections", action="store_true", help="Show person detections and preprocessing")
    
    args = parser.parse_args()
    
    if args.video:
        # Visualize specific video
        if args.with_detections:
            visualize_with_yolo_detections(args.video, num_frames=args.num_frames)
        else:
            visualize_inference_pipeline(args.video, num_sample_frames=args.num_frames)
    else:
        # Batch visualize all test videos
        batch_visualize_test_samples(args.test_dir, num_frames_per_video=args.num_frames)
