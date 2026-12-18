"""
Frame Visualization Utility - Visualize frames after center crop preprocessing
Shows how frames are extracted and processed before being fed to the 3D CNN model
"""

import cv2
import numpy as np
import os
from pathlib import Path
import yaml


class FrameVisualizer:
    """Visualize frame extraction and preprocessing pipeline"""
    
    def __init__(self, config_path="src/config.yaml"):
        """Initialize visualizer with config"""
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.target_size = tuple(self.config['augmentation']['target_size'])
        self.output_dir = "frame_visualizations"
        os.makedirs(self.output_dir, exist_ok=True)
        
    def center_crop_frame(self, frame):
        """Apply center crop to frame (matches model preprocessing)"""
        h, w = frame.shape[:2]
        min_dim = min(h, w)
        start_x = (w - min_dim) // 2
        start_y = (h - min_dim) // 2
        cropped = frame[start_y:start_y + min_dim, start_x:start_x + min_dim]
        return cropped, (start_x, start_y, min_dim)
    
    def visualize_single_frame(self, frame, frame_idx, output_name="frame_comparison"):
        """
        Visualize a single frame through the preprocessing pipeline
        Shows: Original -> Center Cropped -> Resized
        """
        # Step 1: Original frame
        original = frame.copy()
        
        # Step 2: Center crop
        cropped, crop_info = self.center_crop_frame(frame)
        
        # Step 3: Resize to target size
        resized = cv2.resize(cropped, self.target_size, interpolation=cv2.INTER_LINEAR)
        
        # Step 4: Convert BGR to RGB (for visualization)
        resized_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Create comparison image
        h_orig, w_orig = original.shape[:2]
        h_crop, w_crop = cropped.shape[:2]
        h_target, w_target = self.target_size
        
        # Resize all to same height for side-by-side comparison
        display_height = 300
        
        # Resize original maintaining aspect ratio
        scale_orig = display_height / h_orig
        w_orig_display = int(w_orig * scale_orig)
        original_display = cv2.resize(original, (w_orig_display, display_height))
        
        # Resize cropped maintaining aspect ratio
        scale_crop = display_height / h_crop
        w_crop_display = int(w_crop * scale_crop)
        cropped_display = cv2.resize(cropped, (w_crop_display, display_height))
        
        # Resize target (already square)
        resized_display = cv2.resize(resized, (display_height, display_height))
        
        # Create canvas with labels
        total_width = w_orig_display + w_crop_display + display_height + 60
        canvas = np.ones((display_height + 80, total_width, 3), dtype=np.uint8) * 255
        
        # Place images
        canvas[40:40+display_height, 10:10+w_orig_display] = original_display
        canvas[40:40+display_height, 20+w_orig_display:20+w_orig_display+w_crop_display] = cropped_display
        canvas[40:40+display_height, 30+w_orig_display+w_crop_display:30+w_orig_display+w_crop_display+display_height] = resized_display
        
        # Add labels
        cv2.putText(canvas, "Original", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv2.putText(canvas, f"{h_orig}x{w_orig}", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        cv2.putText(canvas, "Center Cropped", (20+w_orig_display, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv2.putText(canvas, f"{h_crop}x{w_crop}", (20+w_orig_display, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        cv2.putText(canvas, "Resized (112x112)", (30+w_orig_display+w_crop_display, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv2.putText(canvas, f"{h_target}x{w_target}", (30+w_orig_display+w_crop_display, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        # Save comparison
        output_path = os.path.join(self.output_dir, f"{output_name}_frame_{frame_idx:04d}.jpg")
        cv2.imwrite(output_path, canvas)
        
        return {
            'original': original,
            'cropped': cropped,
            'resized': resized_rgb,
            'crop_info': crop_info,
            'output_path': output_path
        }
    
    def visualize_video_frames(self, video_path, num_frames=5, output_prefix="video"):
        """
        Extract and visualize frames from a video file
        Shows preprocessing at different points in the video
        """
        if not os.path.exists(video_path):
            print(f"Error: Video file not found: {video_path}")
            return None
        
        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        print(f"\n📹 Video: {os.path.basename(video_path)}")
        print(f"   Total frames: {total_frames}")
        print(f"   FPS: {fps}")
        print(f"   Duration: {total_frames/fps:.2f}s")
        
        # Sample frames evenly throughout video
        frame_indices = np.linspace(0, total_frames - 1, num_frames, dtype=int)
        
        results = []
        for idx, frame_num in enumerate(frame_indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
            ret, frame = cap.read()
            
            if not ret:
                print(f"   ⚠️  Failed to read frame {frame_num}")
                continue
            
            result = self.visualize_single_frame(
                frame, 
                frame_num, 
                output_name=f"{output_prefix}_frame_{frame_num:04d}"
            )
            results.append(result)
            print(f"   ✓ Frame {frame_num:4d} ({frame_num/total_frames*100:5.1f}%) -> {result['output_path']}")
        
        cap.release()
        return results
    
    def visualize_person_region(self, frame, bbox, person_id=0):
        """
        Visualize preprocessing of a detected person region
        Shows: Original bbox -> Center cropped -> Resized
        """
        x1, y1, x2, y2 = bbox
        
        # Extract person region
        person_region = frame[y1:y2, x1:x2].copy()
        
        if person_region.size == 0:
            print(f"Error: Invalid bbox {bbox}")
            return None
        
        # Apply center crop
        cropped, crop_info = self.center_crop_frame(person_region)
        
        # Resize
        resized = cv2.resize(cropped, self.target_size, interpolation=cv2.INTER_LINEAR)
        resized_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # Create visualization
        h_person, w_person = person_region.shape[:2]
        h_crop, w_crop = cropped.shape[:2]
        
        display_height = 250
        
        # Resize for display
        scale_person = display_height / h_person
        w_person_display = int(w_person * scale_person)
        person_display = cv2.resize(person_region, (w_person_display, display_height))
        
        scale_crop = display_height / h_crop
        w_crop_display = int(w_crop * scale_crop)
        cropped_display = cv2.resize(cropped, (w_crop_display, display_height))
        
        resized_display = cv2.resize(resized, (display_height, display_height))
        
        # Create canvas
        total_width = w_person_display + w_crop_display + display_height + 50
        canvas = np.ones((display_height + 70, total_width, 3), dtype=np.uint8) * 255
        
        # Place images
        canvas[40:40+display_height, 10:10+w_person_display] = person_display
        canvas[40:40+display_height, 20+w_person_display:20+w_person_display+w_crop_display] = cropped_display
        canvas[40:40+display_height, 30+w_person_display+w_crop_display:30+w_person_display+w_crop_display+display_height] = resized_display
        
        # Add labels
        cv2.putText(canvas, f"Person Region ({h_person}x{w_person})", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
        cv2.putText(canvas, f"Center Crop ({h_crop}x{w_crop})", (20+w_person_display, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
        cv2.putText(canvas, f"Resized (112x112)", (30+w_person_display+w_crop_display, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
        
        output_path = os.path.join(self.output_dir, f"person_{person_id:03d}_preprocessing.jpg")
        cv2.imwrite(output_path, canvas)
        
        return {
            'person_region': person_region,
            'cropped': cropped,
            'resized': resized_rgb,
            'bbox': bbox,
            'output_path': output_path
        }
    
    def create_frame_sequence_grid(self, frames, sequence_name="sequence"):
        """
        Create a grid visualization of a sequence of frames
        Useful for seeing temporal progression before CNN input
        """
        if len(frames) == 0:
            print("Error: No frames provided")
            return None
        
        # Resize all frames to same size for grid
        grid_size = 112
        
        # Create grid layout (4 columns)
        cols = 4
        rows = (len(frames) + cols - 1) // cols
        
        grid_width = cols * grid_size + (cols - 1) * 5
        grid_height = rows * grid_size + (rows - 1) * 5
        
        canvas = np.ones((grid_height + 40, grid_width, 3), dtype=np.uint8) * 255
        
        for idx, frame in enumerate(frames):
            row = idx // cols
            col = idx % cols
            
            # Resize frame to grid size
            frame_resized = cv2.resize(frame, (grid_size, grid_size))
            
            # Place on canvas
            y_start = 40 + row * (grid_size + 5)
            x_start = col * (grid_size + 5)
            canvas[y_start:y_start+grid_size, x_start:x_start+grid_size] = frame_resized
            
            # Add frame number
            cv2.putText(canvas, f"#{idx}", (x_start + 5, y_start + 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
        
        # Add title
        cv2.putText(canvas, f"Frame Sequence: {sequence_name} ({len(frames)} frames)", 
                   (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        output_path = os.path.join(self.output_dir, f"{sequence_name}_grid.jpg")
        cv2.imwrite(output_path, canvas)
        
        return output_path
    
    def print_preprocessing_info(self, frame_shape, bbox=None):
        """Print detailed preprocessing information"""
        h, w = frame_shape[:2]
        min_dim = min(h, w)
        start_x = (w - min_dim) // 2
        start_y = (h - min_dim) // 2
        
        print("\n" + "="*60)
        print("FRAME PREPROCESSING PIPELINE")
        print("="*60)
        print(f"Original frame shape: {h}x{w} (H x W)")
        print(f"Center crop calculation:")
        print(f"  - min_dim = min({h}, {w}) = {min_dim}")
        print(f"  - start_x = ({w} - {min_dim}) // 2 = {start_x}")
        print(f"  - start_y = ({h} - {min_dim}) // 2 = {start_y}")
        print(f"  - Crop region: [{start_y}:{start_y+min_dim}, {start_x}:{start_x+min_dim}]")
        print(f"After center crop: {min_dim}x{min_dim} (square)")
        print(f"After resize: {self.target_size[0]}x{self.target_size[1]}")
        print(f"Color space: BGR -> RGB")
        print(f"Data type: uint8")
        
        if bbox:
            x1, y1, x2, y2 = bbox
            print(f"\nPerson bbox: ({x1}, {y1}) to ({x2}, {y2})")
            print(f"Person region: {y2-y1}x{x2-x1}")
        
        print("="*60 + "\n")


def visualize_test_video(video_path, num_frames=5):
    """
    Quick function to visualize frames from a test video
    Usage: visualize_test_video("test_samples/video.mp4", num_frames=5)
    """
    visualizer = FrameVisualizer()
    results = visualizer.visualize_video_frames(video_path, num_frames=num_frames)
    
    if results:
        print(f"\n✅ Visualizations saved to: {visualizer.output_dir}/")
        print(f"   Total frames visualized: {len(results)}")
    
    return results


if __name__ == "__main__":
    # Example usage
    visualizer = FrameVisualizer()
    
    # Find test videos
    test_dir = "test_samples"
    if os.path.exists(test_dir):
        video_files = [f for f in os.listdir(test_dir) if f.endswith(('.mp4', '.avi', '.mov'))]
        
        if video_files:
            print(f"Found {len(video_files)} test video(s)")
            for video_file in video_files[:2]:  # Process first 2 videos
                video_path = os.path.join(test_dir, video_file)
                visualizer.visualize_video_frames(video_path, num_frames=5, output_prefix=video_file.split('.')[0])
        else:
            print("No video files found in test_samples/")
    else:
        print(f"test_samples directory not found")
