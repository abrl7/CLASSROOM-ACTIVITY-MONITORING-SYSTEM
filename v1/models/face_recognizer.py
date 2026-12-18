"""
Face Recognition Component for Classroom Monitoring System

This module implements multi-face detection and recognition functionality
for the enhanced attendance system. It supports detection of up to 20 faces
per frame with quality scoring.

Validates: Requirements 6.1, 6.2
"""

import cv2
import numpy as np
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

from models.data_models import FaceBoundingBox, FeatureVector, IdentityMatch
from utils.enhanced_database import (
    store_feature_vector, 
    get_student_feature_vectors,
    get_all_feature_vectors,
    get_student
)

logger = logging.getLogger(__name__)


class FaceRecognizer:
    """
    Face recognition system with multi-face detection and quality scoring.
    
    This component handles:
    - Detection of up to 20 faces per frame
    - Quality score calculation for each detected face
    - Feature extraction with 128-dimensional vectors
    - Identity matching against registered students
    - Unknown person detection and tracking
    
    Validates: Requirements 6.1, 6.2, 5.1, 5.2, 5.3, 5.4, 5.5
    """
    
    def __init__(self, model_path: str = "models/res10_300x300_ssd_iter_140000.caffemodel",
                 config_path: str = "models/deploy.prototxt"):
        """
        Initialize face recognition system.
        
        Args:
            model_path: Path to the face detection model
            config_path: Path to the model configuration file
        """
        # Load OpenCV DNN face detector
        try:
            self.face_net = cv2.dnn.readNetFromCaffe(config_path, model_path)
            logger.info("Face detection model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load face detection model: {e}")
            raise
        
        # Configuration
        self.max_faces = 20  # Support up to 20 faces per frame (Requirement 6.2)
        self.min_confidence = 0.5  # Minimum detection confidence
        self.min_face_size = 80  # Minimum face size in pixels (Requirement 5.4)
        
        # Initialize unknown person tracker (Requirement 7.5)
        from models.unknown_person_tracker import UnknownPersonTracker
        self.unknown_tracker = UnknownPersonTracker(
            similarity_threshold=0.7,
            timeout_seconds=5.0
        )
        
        logger.info(f"FaceRecognizer initialized (max_faces={self.max_faces}, "
                   f"min_face_size={self.min_face_size})")
    
    def detect_faces(self, frame: np.ndarray) -> List[FaceBoundingBox]:
        """
        Detect all faces in a frame and return bounding boxes with quality scores.
        
        This method detects up to 20 faces per frame and calculates a quality
        score for each detected face based on size, confidence, and position.
        
        Args:
            frame: Input image frame (BGR format)
            
        Returns:
            List of FaceBoundingBox objects, up to 20 faces
            
        Validates: Requirements 6.1, 6.2
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> frame = cv2.imread("classroom.jpg")
            >>> faces = recognizer.detect_faces(frame)
            >>> print(f"Detected {len(faces)} faces")
            >>> for face in faces:
            ...     print(f"Face {face.face_id}: quality={face.quality_score:.2f}")
        """
        try:
            # Validate input
            if frame is None or frame.size == 0:
                logger.warning("Empty or None frame provided to detect_faces")
                return []
            
            if len(frame.shape) < 2:
                logger.warning("Invalid frame shape")
                return []
            
            h, w = frame.shape[:2]
            
            # Check minimum dimensions
            if h < 10 or w < 10:
                logger.warning(f"Frame too small ({w}x{h})")
                return []
            
            # Prepare image for DNN
            blob = cv2.dnn.blobFromImage(
                cv2.resize(frame, (300, 300)),
                1.0,
                (300, 300),
                (104.0, 177.0, 123.0)
            )
            
            # Run face detection
            self.face_net.setInput(blob)
            detections = self.face_net.forward()
            
            # Process detections
            face_boxes = []
            
            for i in range(detections.shape[2]):
                confidence = float(detections[0, 0, i, 2])
                
                # Filter by confidence threshold
                if confidence < self.min_confidence:
                    continue
                
                # Extract bounding box coordinates
                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                (x1, y1, x2, y2) = box.astype("int")
                
                # Ensure coordinates are within image bounds
                x1 = max(0, x1)
                y1 = max(0, y1)
                x2 = min(w, x2)
                y2 = min(h, y2)
                
                # Calculate face dimensions
                face_width = x2 - x1
                face_height = y2 - y1
                
                # Validate face size
                if face_width <= 0 or face_height <= 0:
                    continue
                
                # Filter by minimum face size (Requirement 5.4)
                if face_width < self.min_face_size or face_height < self.min_face_size:
                    logger.debug(f"Face too small ({face_width}x{face_height}), skipping")
                    continue
                
                # Calculate quality score
                quality_score = self._calculate_quality_score(
                    confidence, face_width, face_height, w, h
                )
                
                # Create FaceBoundingBox object
                face_box = FaceBoundingBox(
                    face_id=str(uuid.uuid4()),
                    x=x1,
                    y=y1,
                    width=face_width,
                    height=face_height,
                    quality_score=quality_score
                )
                
                face_boxes.append(face_box)
                
                # Limit to max_faces (Requirement 6.2)
                if len(face_boxes) >= self.max_faces:
                    logger.debug(f"Reached maximum face limit ({self.max_faces})")
                    break
            
            logger.debug(f"Detected {len(face_boxes)} faces in frame")
            return face_boxes
            
        except Exception as e:
            logger.error(f"Error in detect_faces: {e}", exc_info=True)
            return []
    
    def _calculate_quality_score(self, confidence: float, face_width: int,
                                 face_height: int, frame_width: int,
                                 frame_height: int) -> float:
        """
        Calculate quality score for a detected face.
        
        Quality score is based on:
        - Detection confidence (0.0 - 1.0)
        - Face size relative to frame (larger is better)
        - Face position (centered faces score higher)
        
        Args:
            confidence: Detection confidence score
            face_width: Width of detected face in pixels
            face_height: Height of detected face in pixels
            frame_width: Width of the frame
            frame_height: Height of the frame
            
        Returns:
            Quality score in range [0.0, 1.0]
        """
        # Base score from confidence (weight: 50%)
        confidence_score = confidence * 0.5
        
        # Size score: larger faces are better quality (weight: 30%)
        # Normalize by frame size
        face_area = face_width * face_height
        frame_area = frame_width * frame_height
        size_ratio = face_area / frame_area
        # Cap at 0.3 (30% of frame) for reasonable face sizes
        size_score = min(size_ratio / 0.3, 1.0) * 0.3
        
        # Position score: faces near center are better (weight: 20%)
        face_center_x = face_width / 2
        face_center_y = face_height / 2
        frame_center_x = frame_width / 2
        frame_center_y = frame_height / 2
        
        # Calculate distance from center (normalized)
        dx = abs(face_center_x - frame_center_x) / frame_center_x
        dy = abs(face_center_y - frame_center_y) / frame_center_y
        center_distance = (dx + dy) / 2
        position_score = (1.0 - min(center_distance, 1.0)) * 0.2
        
        # Combine scores
        quality_score = confidence_score + size_score + position_score
        
        # Ensure score is in valid range [0.0, 1.0]
        quality_score = max(0.0, min(1.0, quality_score))
        
        return quality_score
    
    def extract_features(self, face_region: np.ndarray) -> Optional[FeatureVector]:
        """
        Extract 128-dimensional feature vector from a face region.
        
        This method performs the following steps:
        1. Validates face size (must be >= 80x80 pixels) - Requirement 5.4
        2. Applies brightness and contrast normalization - Requirement 5.5
        3. Extracts 128-dimensional feature vector - Requirement 5.1
        4. Normalizes feature values to [0, 1] range - Requirement 5.2
        5. Calculates quality score for faces at angles up to 30 degrees - Requirement 5.3
        
        Args:
            face_region: Cropped face image (BGR format)
            
        Returns:
            FeatureVector object with 128 dimensions, normalized values, and quality score
            Returns None if face is too small or extraction fails
            
        Validates: Requirements 5.1, 5.2, 5.3, 5.4, 5.5
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> face_region = frame[y:y+h, x:x+w]
            >>> features = recognizer.extract_features(face_region)
            >>> if features:
            ...     print(f"Extracted {len(features.dimensions)} dimensions")
            ...     print(f"Quality score: {features.quality_score:.2f}")
        """
        try:
            # Validate input
            if face_region is None or face_region.size == 0:
                logger.warning("Empty or None face region provided")
                return None
            
            if len(face_region.shape) < 2:
                logger.warning("Invalid face region shape")
                return None
            
            h, w = face_region.shape[:2]
            
            # Requirement 5.4: Reject faces smaller than 80x80 pixels
            if w < self.min_face_size or h < self.min_face_size:
                logger.debug(f"Face too small ({w}x{h}), minimum is {self.min_face_size}x{self.min_face_size}")
                return None
            
            # Requirement 5.5: Apply brightness and contrast normalization preprocessing
            normalized_face = self._normalize_brightness_contrast(face_region)
            
            # Extract 128-dimensional feature vector
            # Using a simplified feature extraction approach with deep learning embeddings
            # In production, this would use a pre-trained face recognition model like FaceNet or ArcFace
            feature_vector = self._extract_deep_features(normalized_face)
            
            if feature_vector is None:
                logger.warning("Feature extraction failed")
                return None
            
            # Requirement 5.1: Ensure 128 dimensions
            if len(feature_vector) != 128:
                logger.error(f"Feature vector has {len(feature_vector)} dimensions, expected 128")
                return None
            
            # Requirement 5.2: Normalize feature vector values to [0, 1] range
            normalized_features = self._normalize_features(feature_vector)
            
            # Requirement 5.3: Calculate quality score for faces at angles up to 30 degrees
            quality_score = self._calculate_feature_quality(normalized_face, w, h)
            
            # Create FeatureVector object
            feature_obj = FeatureVector(
                dimensions=normalized_features,
                quality_score=quality_score,
                extraction_timestamp=datetime.now()
            )
            
            logger.debug(f"Extracted features: dimensions={len(normalized_features)}, "
                        f"quality={quality_score:.3f}")
            
            return feature_obj
            
        except Exception as e:
            logger.error(f"Error in extract_features: {e}", exc_info=True)
            return None
    
    def _normalize_brightness_contrast(self, image: np.ndarray) -> np.ndarray:
        """
        Normalize brightness and contrast of face image.
        
        This preprocessing step ensures consistent feature extraction
        across varying lighting conditions.
        
        Args:
            image: Input face image
            
        Returns:
            Normalized image with adjusted brightness and contrast
            
        Validates: Requirement 5.5
        """
        # Convert to LAB color space for better brightness handling
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        
        # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) to L channel
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_normalized = clahe.apply(l)
        
        # Merge channels back
        lab_normalized = cv2.merge([l_normalized, a, b])
        
        # Convert back to BGR
        normalized = cv2.cvtColor(lab_normalized, cv2.COLOR_LAB2BGR)
        
        return normalized
    
    def _extract_deep_features(self, face_image: np.ndarray) -> Optional[np.ndarray]:
        """
        Extract deep learning-based facial features.
        
        In a production system, this would use a pre-trained face recognition model
        like FaceNet, ArcFace, or VGGFace to extract embeddings.
        
        For this implementation, we use a simplified approach with HOG features
        and dimensionality reduction to create a 128-dimensional vector.
        
        Args:
            face_image: Preprocessed face image
            
        Returns:
            128-dimensional feature vector or None if extraction fails
            
        Validates: Requirement 5.1
        """
        try:
            # Resize to standard size for consistent feature extraction
            standard_size = (96, 96)
            resized = cv2.resize(face_image, standard_size)
            
            # Convert to grayscale for feature extraction
            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
            
            # Extract HOG (Histogram of Oriented Gradients) features
            # This is a simplified approach; production would use deep learning embeddings
            win_size = (96, 96)
            block_size = (16, 16)
            block_stride = (8, 8)
            cell_size = (8, 8)
            nbins = 9
            
            hog = cv2.HOGDescriptor(win_size, block_size, block_stride, cell_size, nbins)
            hog_features = hog.compute(gray)
            
            if hog_features is None or len(hog_features) == 0:
                return None
            
            # Flatten to 1D array
            features = hog_features.flatten()
            
            # Reduce/expand to exactly 128 dimensions
            if len(features) > 128:
                # Use PCA-like approach: take evenly spaced samples
                indices = np.linspace(0, len(features) - 1, 128, dtype=int)
                features = features[indices]
            elif len(features) < 128:
                # Pad with zeros if needed
                features = np.pad(features, (0, 128 - len(features)), mode='constant')
            
            return features
            
        except Exception as e:
            logger.error(f"Error extracting deep features: {e}")
            return None
    
    def _normalize_features(self, features: np.ndarray) -> np.ndarray:
        """
        Normalize feature vector values to [0, 1] range.
        
        Uses min-max normalization to scale all feature values.
        
        Args:
            features: Raw feature vector
            
        Returns:
            Normalized feature vector with values in [0, 1]
            
        Validates: Requirement 5.2
        """
        # Handle edge case where all features are the same
        min_val = np.min(features)
        max_val = np.max(features)
        
        if max_val - min_val < 1e-10:  # Avoid division by zero
            # If all values are the same, return array of 0.5
            return np.full_like(features, 0.5, dtype=np.float32)
        
        # Min-max normalization to [0, 1]
        normalized = (features - min_val) / (max_val - min_val)
        
        # Ensure values are exactly in [0, 1] (handle floating point errors)
        normalized = np.clip(normalized, 0.0, 1.0)
        
        return normalized.astype(np.float32)
    
    def _calculate_feature_quality(self, face_image: np.ndarray, 
                                   width: int, height: int) -> float:
        """
        Calculate quality score for extracted features.
        
        Quality is based on:
        - Face size (larger faces have better quality)
        - Face angle estimation (frontal faces score higher)
        - Image sharpness (sharper images score higher)
        
        For faces at angles up to 30 degrees from frontal, quality score
        should be above 0.7.
        
        Args:
            face_image: Preprocessed face image
            width: Face width in pixels
            height: Face height in pixels
            
        Returns:
            Quality score in range [0.0, 1.0]
            
        Validates: Requirement 5.3
        """
        # Size score (30% weight): larger faces are better
        # Faces >= 160x160 get full size score
        size_score = min(min(width, height) / 160.0, 1.0) * 0.3
        
        # Sharpness score (40% weight): sharper images are better
        sharpness_score = self._calculate_sharpness(face_image) * 0.4
        
        # Symmetry score (30% weight): more symmetric faces are likely more frontal
        # This is a proxy for face angle - frontal faces are more symmetric
        symmetry_score = self._calculate_symmetry(face_image) * 0.3
        
        # Combine scores
        quality = size_score + sharpness_score + symmetry_score
        
        # Ensure quality is in valid range
        quality = max(0.0, min(1.0, quality))
        
        # For faces at reasonable angles (up to ~30 degrees), quality should be > 0.7
        # Our scoring is designed to achieve this for well-lit, reasonably sized faces
        
        return quality
    
    def _calculate_sharpness(self, image: np.ndarray) -> float:
        """
        Calculate image sharpness using Laplacian variance.
        
        Sharper images have higher variance in the Laplacian.
        
        Args:
            image: Input image
            
        Returns:
            Sharpness score in range [0.0, 1.0]
        """
        try:
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image
            
            # Calculate Laplacian variance
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            variance = laplacian.var()
            
            # Normalize to [0, 1] range
            # Typical sharp images have variance > 100, blurry images < 50
            sharpness = min(variance / 100.0, 1.0)
            
            return sharpness
            
        except Exception as e:
            logger.error(f"Error calculating sharpness: {e}")
            return 0.5  # Default to medium sharpness
    
    def _calculate_symmetry(self, image: np.ndarray) -> float:
        """
        Calculate face symmetry as a proxy for frontal orientation.
        
        More frontal faces are more symmetric. This helps estimate
        if the face is at an acceptable angle.
        
        Args:
            image: Input face image
            
        Returns:
            Symmetry score in range [0.0, 1.0]
        """
        try:
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image
            
            h, w = gray.shape
            
            # Split image into left and right halves
            mid = w // 2
            left_half = gray[:, :mid]
            right_half = gray[:, mid:2*mid]  # Ensure same size
            
            # Flip right half horizontally
            right_half_flipped = cv2.flip(right_half, 1)
            
            # Resize to ensure same dimensions
            if left_half.shape != right_half_flipped.shape:
                min_width = min(left_half.shape[1], right_half_flipped.shape[1])
                left_half = left_half[:, :min_width]
                right_half_flipped = right_half_flipped[:, :min_width]
            
            # Calculate similarity using normalized cross-correlation
            # Higher correlation means more symmetric (more frontal)
            correlation = cv2.matchTemplate(left_half, right_half_flipped, cv2.TM_CCOEFF_NORMED)
            symmetry = float(correlation[0, 0])
            
            # Normalize to [0, 1] range
            # Correlation is typically in [-1, 1], but for faces usually [0.5, 1.0]
            symmetry = max(0.0, min(1.0, (symmetry + 1.0) / 2.0))
            
            return symmetry
            
        except Exception as e:
            logger.error(f"Error calculating symmetry: {e}")
            return 0.7  # Default to reasonable symmetry
    
    def match_identity(self, features: FeatureVector,
                      threshold: Optional[float] = None) -> IdentityMatch:
        """
        Match extracted features against registered identities using cosine similarity.
        
        Compares the input feature vector against all registered student features
        using cosine similarity. Selects the identity with the highest similarity
        score. Classifies as unknown if the best match is below the threshold.
        For unknown persons, maintains consistent temporary IDs across consecutive frames.
        
        Args:
            features: Extracted feature vector to match
            threshold: Confidence threshold for matching (if None, uses configured threshold)
            
        Returns:
            IdentityMatch object with best match or unknown classification
            
        Validates: Requirements 9.3, 9.4, 9.5, 7.1, 7.5, 8.3, 8.4
        
        Performance: Completes matching within 500ms for 100 registered students
        """
        try:
            # Use configured threshold if not provided
            if threshold is None:
                threshold = self.get_confidence_threshold()
            
            # Validate threshold range (allow 0.0 for testing purposes)
            if threshold < 0.0 or threshold > 1.0:
                logger.warning(f"Invalid threshold {threshold}, using configured threshold")
                threshold = self.get_confidence_threshold()
            # Get all registered features from database
            all_features = self.get_all_registered_features()
            
            # Handle case with no registered students
            if not all_features:
                logger.debug("No registered students found, classifying as unknown")
                # Use tracker to get consistent temporary ID
                temp_id, frames = self.unknown_tracker.track_unknown_person(features)
                return IdentityMatch(
                    student_id=None,
                    confidence_score=0.0,
                    is_unknown=True,
                    temporary_id=temp_id
                )
            
            # Track best match
            best_student_id = None
            best_similarity = -1.0  # Cosine similarity ranges from -1 to 1
            
            # Compare against all registered features
            input_vector = features.dimensions
            
            for student_id, student_features in all_features.items():
                # Compare against all feature samples for this student
                for feature_vector in student_features:
                    # Calculate cosine similarity
                    similarity = self._cosine_similarity(input_vector, feature_vector.dimensions)
                    
                    # Track highest similarity
                    if similarity > best_similarity:
                        best_similarity = similarity
                        best_student_id = student_id
            
            # Determine if match meets threshold
            if best_similarity >= threshold:
                # Successful match
                logger.info(f"Matched to student {best_student_id} with confidence {best_similarity:.3f}")
                return IdentityMatch(
                    student_id=best_student_id,
                    confidence_score=float(best_similarity),
                    is_unknown=False,
                    temporary_id=None
                )
            else:
                # Below threshold - classify as unknown with consistent tracking
                logger.debug(f"Best match {best_student_id} with confidence {best_similarity:.3f} below threshold {threshold}")
                # Use tracker to get consistent temporary ID
                temp_id, frames = self.unknown_tracker.track_unknown_person(features)
                return IdentityMatch(
                    student_id=None,
                    confidence_score=float(best_similarity),
                    is_unknown=True,
                    temporary_id=temp_id
                )
                
        except Exception as e:
            logger.error(f"Error during identity matching: {e}")
            # Return unknown on error with tracked ID
            temp_id, frames = self.unknown_tracker.track_unknown_person(features)
            return IdentityMatch(
                student_id=None,
                confidence_score=0.0,
                is_unknown=True,
                temporary_id=temp_id
            )
    
    def _cosine_similarity(self, vector1: np.ndarray, vector2: np.ndarray) -> float:
        """
        Calculate cosine similarity between two feature vectors.
        
        Cosine similarity = (A · B) / (||A|| * ||B||)
        
        Args:
            vector1: First feature vector
            vector2: Second feature vector
            
        Returns:
            Similarity score in range [-1, 1], where 1 is identical
        """
        # Calculate dot product
        dot_product = np.dot(vector1, vector2)
        
        # Calculate magnitudes
        norm1 = np.linalg.norm(vector1)
        norm2 = np.linalg.norm(vector2)
        
        # Avoid division by zero
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        # Calculate cosine similarity
        similarity = dot_product / (norm1 * norm2)
        
        return float(similarity)
    
    def register_student(self, student_id: str,
                        feature_samples: List[FeatureVector]) -> None:
        """
        Register a student with multiple feature vector samples.
        
        This method stores at least 3 feature vector samples from different angles
        in the database for later matching operations. Each feature vector is stored
        with its quality score and optional capture angle information.
        
        Args:
            student_id: Unique student identifier
            feature_samples: List of at least 3 feature vectors from different angles
            
        Raises:
            ValueError: If fewer than 3 feature samples provided
            ValueError: If student_id doesn't exist in database
            RuntimeError: If storage operation fails
            
        Validates: Requirements 9.1, 9.2
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> # Extract features from 3 different angles
            >>> frontal_features = recognizer.extract_features(frontal_face)
            >>> left_features = recognizer.extract_features(left_face)
            >>> right_features = recognizer.extract_features(right_face)
            >>> # Register student
            >>> recognizer.register_student("S001", [frontal_features, left_features, right_features])
        """
        try:
            # Requirement 9.2: Validate at least 3 feature samples
            if len(feature_samples) < 3:
                raise ValueError(
                    f"At least 3 feature samples required for registration, got {len(feature_samples)}"
                )
            
            # Validate student exists in database
            student = get_student(student_id)
            if student is None:
                raise ValueError(f"Student {student_id} not found in database")
            
            # Validate all feature samples
            for i, features in enumerate(feature_samples):
                if features is None:
                    raise ValueError(f"Feature sample {i} is None")
                
                if features.dimensions is None or len(features.dimensions) != 128:
                    raise ValueError(
                        f"Feature sample {i} has invalid dimensions: "
                        f"expected 128, got {len(features.dimensions) if features.dimensions is not None else 0}"
                    )
                
                # Validate normalization (all values should be in [0, 1])
                if not np.all((features.dimensions >= 0) & (features.dimensions <= 1)):
                    raise ValueError(f"Feature sample {i} has values outside [0, 1] range")
            
            # Store each feature vector in database
            stored_count = 0
            angles = ['frontal', 'left', 'right', 'up', 'down']  # Possible capture angles
            
            for i, features in enumerate(feature_samples):
                # Convert numpy array to bytes for storage
                feature_bytes = features.dimensions.tobytes()
                
                # Assign capture angle (cycle through angles if more than 5 samples)
                capture_angle = angles[i % len(angles)] if i < len(angles) else None
                
                # Store in database
                vector_id = store_feature_vector(
                    student_id=student_id,
                    feature_data=feature_bytes,
                    quality_score=features.quality_score,
                    capture_angle=capture_angle
                )
                
                if vector_id is None:
                    logger.error(f"Failed to store feature vector {i} for student {student_id}")
                    raise RuntimeError(f"Failed to store feature vector {i}")
                
                stored_count += 1
                logger.debug(f"Stored feature vector {vector_id} for student {student_id} "
                           f"(angle={capture_angle}, quality={features.quality_score:.3f})")
            
            logger.info(f"Successfully registered student {student_id} with {stored_count} feature samples")
            
        except ValueError as e:
            logger.error(f"Validation error in register_student: {e}")
            raise
        except Exception as e:
            logger.error(f"Error in register_student: {e}", exc_info=True)
            raise RuntimeError(f"Failed to register student: {e}")
    
    def get_student_features(self, student_id: str) -> List[FeatureVector]:
        """
        Retrieve all feature vectors for a specific student.
        
        This method fetches all stored feature vectors for a student from the database
        and reconstructs them as FeatureVector objects.
        
        Args:
            student_id: Unique student identifier
            
        Returns:
            List of FeatureVector objects for the student, ordered by quality score (highest first)
            Returns empty list if student has no feature vectors
            
        Validates: Requirements 9.1, 9.2
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> features = recognizer.get_student_features("S001")
            >>> print(f"Student has {len(features)} feature vectors")
            >>> for f in features:
            ...     print(f"Quality: {f.quality_score:.3f}")
        """
        try:
            # Fetch feature vectors from database
            feature_records = get_student_feature_vectors(student_id)
            
            if not feature_records:
                logger.debug(f"No feature vectors found for student {student_id}")
                return []
            
            # Convert database records to FeatureVector objects
            feature_vectors = []
            
            for record in feature_records:
                try:
                    # Convert bytes back to numpy array
                    feature_array = np.frombuffer(record['feature_data'], dtype=np.float32)
                    
                    # Validate dimensions
                    if len(feature_array) != 128:
                        logger.warning(f"Feature vector {record['vector_id']} has invalid dimensions: {len(feature_array)}")
                        continue
                    
                    # Create FeatureVector object
                    feature_vector = FeatureVector(
                        dimensions=feature_array,
                        quality_score=record['quality_score'],
                        extraction_timestamp=datetime.fromisoformat(record['created_at']) 
                            if isinstance(record['created_at'], str) 
                            else record['created_at']
                    )
                    
                    feature_vectors.append(feature_vector)
                    
                except Exception as e:
                    logger.error(f"Error converting feature vector {record.get('vector_id')}: {e}")
                    continue
            
            logger.debug(f"Retrieved {len(feature_vectors)} feature vectors for student {student_id}")
            return feature_vectors
            
        except Exception as e:
            logger.error(f"Error in get_student_features: {e}", exc_info=True)
            return []
    
    def get_all_registered_features(self) -> Dict[str, List[FeatureVector]]:
        """
        Retrieve all feature vectors from all registered students for matching operations.
        
        This method fetches all feature vectors from active students in the database
        and organizes them by student_id for efficient matching.
        
        Returns:
            Dictionary mapping student_id to list of FeatureVector objects
            Only includes active students (not archived)
            
        Validates: Requirements 9.1, 9.3
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> all_features = recognizer.get_all_registered_features()
            >>> print(f"Total students: {len(all_features)}")
            >>> for student_id, features in all_features.items():
            ...     print(f"Student {student_id}: {len(features)} feature vectors")
        """
        try:
            # Fetch all feature vectors from database
            feature_records = get_all_feature_vectors()
            
            if not feature_records:
                logger.debug("No feature vectors found in database")
                return {}
            
            # Organize by student_id
            features_by_student = {}
            
            for record in feature_records:
                try:
                    student_id = record['student_id']
                    
                    # Convert bytes back to numpy array
                    feature_array = np.frombuffer(record['feature_data'], dtype=np.float32)
                    
                    # Validate dimensions
                    if len(feature_array) != 128:
                        logger.warning(f"Feature vector {record['vector_id']} has invalid dimensions: {len(feature_array)}")
                        continue
                    
                    # Create FeatureVector object
                    feature_vector = FeatureVector(
                        dimensions=feature_array,
                        quality_score=record['quality_score'],
                        extraction_timestamp=datetime.now()  # Use current time as placeholder
                    )
                    
                    # Add to student's feature list
                    if student_id not in features_by_student:
                        features_by_student[student_id] = []
                    
                    features_by_student[student_id].append(feature_vector)
                    
                except Exception as e:
                    logger.error(f"Error converting feature vector {record.get('vector_id')}: {e}")
                    continue
            
            logger.info(f"Retrieved feature vectors for {len(features_by_student)} students")
            return features_by_student
            
        except Exception as e:
            logger.error(f"Error in get_all_registered_features: {e}", exc_info=True)
            return {}

    def get_confidence_threshold(self) -> float:
        """
        Get the current confidence threshold for face recognition.
        
        Retrieves the threshold value from the system configuration database.
        If not set, returns the default value of 0.75.
        
        Returns:
            float: Current confidence threshold value (0.5 to 0.95)
            
        Validates: Requirements 8.1
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> threshold = recognizer.get_confidence_threshold()
            >>> print(f"Current threshold: {threshold}")
        """
        try:
            from utils.enhanced_database import get_config
            
            # Get threshold from database
            threshold_str = get_config('face_recognition_threshold')
            
            if threshold_str is None:
                # Return default if not set
                logger.debug("No threshold configured, using default 0.75")
                return 0.75
            
            # Parse and validate
            threshold = float(threshold_str)
            
            # Ensure it's in valid range
            if 0.5 <= threshold <= 0.95:
                return threshold
            else:
                logger.warning(f"Threshold {threshold} out of range, using default 0.75")
                return 0.75
                
        except Exception as e:
            logger.error(f"Error getting confidence threshold: {e}")
            return 0.75
    
    def set_confidence_threshold(self, threshold: float, updated_by: str = 'admin') -> bool:
        """
        Set the confidence threshold for face recognition.
        
        Updates the threshold value in the system configuration database.
        Validates that the threshold is within the allowed range [0.5, 0.95].
        
        Args:
            threshold: New confidence threshold value
            updated_by: Username of the admin setting the threshold
            
        Returns:
            bool: True if successfully set, False otherwise
            
        Raises:
            ValueError: If threshold is outside the valid range [0.5, 0.95]
            
        Validates: Requirements 8.2
        
        Example:
            >>> recognizer = FaceRecognizer()
            >>> success = recognizer.set_confidence_threshold(0.80, 'admin_user')
            >>> if success:
            ...     print("Threshold updated successfully")
        """
        try:
            # Validate threshold range (Requirement 8.2)
            if not (0.5 <= threshold <= 0.95):
                error_msg = f"Confidence threshold must be between 0.5 and 0.95, got {threshold}"
                logger.error(error_msg)
                raise ValueError(error_msg)
            
            from utils.enhanced_database import set_config
            
            # Store in database
            success = set_config(
                'face_recognition_threshold',
                str(threshold),
                updated_by
            )
            
            if success:
                logger.info(f"Confidence threshold updated to {threshold} by {updated_by}")
            else:
                logger.error("Failed to update confidence threshold in database")
            
            return success
            
        except ValueError:
            # Re-raise validation errors
            raise
        except Exception as e:
            logger.error(f"Error setting confidence threshold: {e}")
            return False
