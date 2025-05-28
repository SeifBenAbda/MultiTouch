import math
from typing import Dict, List, Tuple

class GestureRecognizer:
    def __init__(self):
        self.active_cursors = {}
        self.gesture_history = {}
        self.pinch_threshold = 0.1
        self.rotation_threshold = 0.1
        
    def add_cursor(self, cursor_id, x, y):
        """Register a new cursor/touch point"""
        self.active_cursors[cursor_id] = {
            'position': (x, y),
            'start_position': (x, y),
            'last_position': (x, y),
            'path': [(x, y)]
        }
        self.gesture_history[cursor_id] = []
        
    def update_cursor(self, cursor_id, x, y):
        """Update the position of an existing cursor/touch point"""
        if cursor_id in self.active_cursors:
            cursor_data = self.active_cursors[cursor_id]
            cursor_data['last_position'] = cursor_data['position']
            cursor_data['position'] = (x, y)
            cursor_data['path'].append((x, y))
            
    def remove_cursor(self, cursor_id):
        """Remove a cursor/touch point"""
        if cursor_id in self.active_cursors:
            del self.active_cursors[cursor_id]
        if cursor_id in self.gesture_history:
            del self.gesture_history[cursor_id]
            
    def detect_pinch(self) -> Tuple[bool, float]:
        """Detect pinch gesture between two touch points
        
        Returns:
            Tuple[bool, float]: (is_pinch_detected, scale_factor)
        """
        if len(self.active_cursors) != 2:
            return False, 1.0
            
        cursor_ids = list(self.active_cursors.keys())
        cursor1 = self.active_cursors[cursor_ids[0]]
        cursor2 = self.active_cursors[cursor_ids[1]]
        
        # Calculate distance between points
        last_dist = self._distance(cursor1['last_position'], cursor2['last_position'])
        current_dist = self._distance(cursor1['position'], cursor2['position'])
        
        # Calculate scale factor
        if last_dist > 0:
            scale_factor = current_dist / last_dist
            if abs(scale_factor - 1.0) > self.pinch_threshold:
                return True, scale_factor
                
        return False, 1.0
        
    def detect_rotation(self) -> Tuple[bool, float]:
        """Detect rotation gesture between two touch points
        
        Returns:
            Tuple[bool, float]: (is_rotation_detected, rotation_angle_in_radians)
        """
        if len(self.active_cursors) != 2:
            return False, 0
            
        cursor_ids = list(self.active_cursors.keys())
        cursor1 = self.active_cursors[cursor_ids[0]]
        cursor2 = self.active_cursors[cursor_ids[1]]
        
        # Calculate angle between points
        last_angle = self._angle(cursor1['last_position'], cursor2['last_position'])
        current_angle = self._angle(cursor1['position'], cursor2['position'])
        
        # Calculate rotation angle
        angle_diff = current_angle - last_angle
        
        # Normalize angle
        if angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        elif angle_diff < -math.pi:
            angle_diff += 2 * math.pi
            
        if abs(angle_diff) > self.rotation_threshold:
            return True, angle_diff
            
        return False, 0
        
    def detect_swipe(self, cursor_id) -> Tuple[bool, str]:
        """Detect swipe gesture for a single touch point
        
        Args:
            cursor_id: The ID of the cursor to check for swipe gesture
            
        Returns:
            Tuple[bool, str]: (is_swipe_detected, direction)
        """
        if cursor_id not in self.active_cursors:
            return False, ""
            
        cursor = self.active_cursors[cursor_id]
        path = cursor['path']
        
        if len(path) < 3:
            return False, ""
            
        start_x, start_y = path[0]
        end_x, end_y = path[-1]
        
        dx = end_x - start_x
        dy = end_y - start_y
        
        distance = math.sqrt(dx*dx + dy*dy)
        
        # Minimum distance for a swipe
        if distance < 0.2:
            return False, ""
            
        # Determine direction
        angle = math.atan2(dy, dx)
        
        if -math.pi/4 <= angle <= math.pi/4:
            return True, "right"
        elif math.pi/4 < angle <= 3*math.pi/4:
            return True, "down"
        elif -3*math.pi/4 <= angle < -math.pi/4:
            return True, "up"
        else:
            return True, "left"
            
    def _distance(self, p1, p2):
        """Calculate Euclidean distance between two points"""
        return math.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)
        
    def _angle(self, p1, p2):
        """Calculate angle between two points (in radians)"""
        return math.atan2(p2[1] - p1[1], p2[0] - p1[0])
