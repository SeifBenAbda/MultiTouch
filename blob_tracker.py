import cv2
import numpy as np
import time
from scipy.spatial import distance

class BlobTracker:
    def __init__(self, max_distance=50):
        self.tracked_blobs = []  # List of [id, [cx, cy]] for tracked blobs
        self.next_id = 1  # ID counter for new blobs
        self.max_distance = max_distance  # Maximum distance for considering the same blob
        self.prev_frame_blobs = []  # Blobs from previous frame for visualization

    def update(self, contours):
        current_frame_blobs = []
        
        # Extract center points from current contours
        for contour in contours:
            area = cv2.contourArea(contour)
            if 6 < area < 100 and len(contour) >= 5:
                # Calculate center of blob
                M = cv2.moments(contour)
                if M['m00'] != 0:
                    cx = int(M['m10'] / M['m00'])
                    cy = int(M['m01'] / M['m00'])
                    ellipse = cv2.fitEllipse(contour)
                    current_frame_blobs.append({'center': (cx, cy), 'ellipse': ellipse, 'id': None})
        
        # If no previous blobs, assign new IDs to all
        if not self.tracked_blobs:
            for blob in current_frame_blobs:
                blob['id'] = self.next_id
                self.next_id += 1
                self.tracked_blobs.append([blob['id'], blob['center']])
            self.prev_frame_blobs = current_frame_blobs
            return current_frame_blobs
            
        # Calculate distances between current and previous blobs
        # Nearest neighbor matching
        unmatched_current = list(range(len(current_frame_blobs)))
        unmatched_prev = list(range(len(self.tracked_blobs)))
        
        # Match blobs using nearest neighbor
        matches = []
        for i, current_blob in enumerate(current_frame_blobs):
            if i not in unmatched_current:
                continue
                
            min_dist = float('inf')
            best_match = -1
            
            for j, (blob_id, blob_center) in enumerate(self.tracked_blobs):
                if j not in unmatched_prev:
                    continue
                    
                dist = distance.euclidean(current_blob['center'], blob_center)
                if dist < min_dist and dist < self.max_distance:
                    min_dist = dist
                    best_match = j
            
            if best_match != -1:
                matches.append((i, best_match))
                unmatched_current.remove(i)
                unmatched_prev.remove(best_match)
        
        # Assign IDs based on matches
        for current_idx, prev_idx in matches:
            current_frame_blobs[current_idx]['id'] = self.tracked_blobs[prev_idx][0]
        
        # Assign new IDs to unmatched current blobs
        for idx in unmatched_current:
            current_frame_blobs[idx]['id'] = self.next_id
            self.next_id += 1
        
        # Update tracked blobs
        self.tracked_blobs = []
        for blob in current_frame_blobs:
            self.tracked_blobs.append([blob['id'], blob['center']])
        
        # Store for visualization
        self.prev_frame_blobs = current_frame_blobs
        
        return current_frame_blobs
        
    def draw_blobs(self, image):
        result = image.copy()
        
        # Draw blobs with their IDs
        for blob in self.prev_frame_blobs:
            center = blob['center']
            ellipse = blob['ellipse']
            blob_id = blob['id']
            
            # Draw ellipse around blob
            cv2.ellipse(result, ellipse, (0, 255, 0), 2)
            
            # Draw center crosshair
            cv2.drawMarker(result, center, (255, 0, 0), cv2.MARKER_CROSS, 20, 2)
            
            # Draw ID
            cv2.putText(result, f"ID:{blob_id}", (center[0] + 10, center[1] - 10), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        
        return result