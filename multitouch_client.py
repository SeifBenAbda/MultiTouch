import pygame
import math
import time
from pythonosc import dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
import threading
from collections import deque
import numpy as np
from gesture_recognizer import ShapeRecognizer

class TuioCursor:
    """Represents a TUIO cursor/touch point"""
    def __init__(self, session_id, x, y):
        self.session_id = session_id
        self.x = x
        self.y = y
        self.x_vel = 0.0
        self.y_vel = 0.0
        self.acceleration = 0.0
        self.path = deque(maxlen=50)  # Store path for gesture recognition
        self.path.append((x, y))
        self.start_time = time.time()

    def update(self, x, y, x_vel, y_vel, acceleration):
        self.x = x
        self.y = y
        self.x_vel = x_vel
        self.y_vel = y_vel
        self.acceleration = acceleration
        self.path.append((x, y))

class DrawableObject:
    """Base class for drawable and manipulatable objects"""
    def __init__(self, x, y, size=50, shape_type="circle", points=None):
        self.x = x
        self.y = y
        self.size = size
        self.color = (100, 150, 255)
        self.rotation = 0
        self.selected = False
        self.shape_type = shape_type  # Type of shape: circle, triangle, square, etc.
        self.points = points or []  # Points defining the shape
        
        # Generate default points for basic shapes if not provided
        if not self.points:
            self.generate_shape_points()

    def generate_shape_points(self):
        """Generate points for standard shapes based on shape_type"""
        if self.shape_type == "circle":
            # For circle, we'll use a 16-point approximation
            num_points = 16
            self.points = []
            for i in range(num_points):
                angle = (2 * math.pi * i) / num_points
                px = self.size * math.cos(angle)
                py = self.size * math.sin(angle)
                self.points.append((px, py))
        elif self.shape_type == "triangle":
            # Equilateral triangle
            self.points = [
                (0, -self.size),                  # Top
                (self.size * 0.866, self.size/2), # Bottom right
                (-self.size * 0.866, self.size/2) # Bottom left
            ]
        elif self.shape_type == "rectangle":
            w = self.size * 1.2
            h = self.size * 0.7
            self.points = [
                (-w, -h), (w, -h), (w, h), (-w, h)
            ]
        elif self.shape_type == "star":
            # 5-pointed star
            self.points = []
            for i in range(5):
                # Outer point
                angle_out = (2 * math.pi * i) / 5 - math.pi/2
                x_out = self.size * math.cos(angle_out)
                y_out = self.size * math.sin(angle_out)
                self.points.append((x_out, y_out))
                
                # Inner point
                angle_in = (2 * math.pi * i) / 5 + math.pi/5 - math.pi/2
                x_in = (self.size * 0.4) * math.cos(angle_in)
                y_in = (self.size * 0.4) * math.sin(angle_in)
                self.points.append((x_in, y_in))
        elif self.shape_type == "arrow":
            # Simple arrow shape
            w = self.size * 0.8
            h = self.size
            self.points = [
                (0, -h),      # Tip
                (-w/2, 0),    # Left wing
                (-w/4, 0),    # Left indent
                (-w/4, h/2),  # Left base
                (w/4, h/2),   # Right base
                (w/4, 0),     # Right indent
                (w/2, 0)      # Right wing
            ]

    def contains_point(self, x, y):
        """Check if point is inside object"""
        # For circles, use the old calculation
        if self.shape_type == "circle":
            dx = x - self.x
            dy = y - self.y
            return (dx * dx + dy * dy) <= (self.size * self.size)
            
        # For other shapes, use point-in-polygon algorithm
        # First, transform the point to object's local space
        local_x = x - self.x
        local_y = y - self.y
        
        # Rotate the point to match the object's orientation
        cos_r = math.cos(-self.rotation)
        sin_r = math.sin(-self.rotation)
        rx = local_x * cos_r - local_y * sin_r
        ry = local_x * sin_r + local_y * cos_r
        
        # Ray casting algorithm for point in polygon
        inside = False
        n = len(self.points)
        for i in range(n):
            j = (i + 1) % n
            if ((self.points[i][1] > ry) != (self.points[j][1] > ry)) and \
               (rx < self.points[i][0] + (self.points[j][0] - self.points[i][0]) * \
                (ry - self.points[i][1]) / (self.points[j][1] - self.points[i][1])):
                inside = not inside
                
        return inside

    def translate(self, dx, dy):
        """Move object by dx, dy"""
        self.x += dx
        self.y += dy

    def scale(self, factor, center_x, center_y):
        """Scale object around center point"""
        # Move to origin relative to center
        rel_x = self.x - center_x
        rel_y = self.y - center_y

        # Scale
        rel_x *= factor
        rel_y *= factor
        self.size *= factor

        # Move back
        self.x = center_x + rel_x
        self.y = center_y + rel_y

    def rotate(self, angle, center_x, center_y):
        """Rotate object around center point"""
        # Move to origin relative to center
        rel_x = self.x - center_x
        rel_y = self.y - center_y

        # Rotate
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        new_x = rel_x * cos_a - rel_y * sin_a
        new_y = rel_x * sin_a + rel_y * cos_a

        # Move back
        self.x = center_x + new_x
        self.y = center_y + new_y
        self.rotation += angle
        
    def draw(self, screen):
        """Draw the object"""
        color = (255, 100, 100) if self.selected else self.color
        
        if self.shape_type == "circle":
            # Draw circle
            pygame.draw.circle(screen, color, (int(self.x), int(self.y)), int(self.size))
        else:
            # Draw polygon
            transformed_points = []
            for point in self.points:
                # Rotate point
                px, py = point
                cos_r = math.cos(self.rotation)
                sin_r = math.sin(self.rotation)
                rotated_x = px * cos_r - py * sin_r
                rotated_y = px * sin_r + py * cos_r
                
                # Translate to object position
                screen_x = int(rotated_x + self.x)
                screen_y = int(rotated_y + self.y)
                transformed_points.append((screen_x, screen_y))
                
            # Draw the polygon
            if len(transformed_points) >= 3:
                pygame.draw.polygon(screen, color, transformed_points)
        
        # Draw rotation indicator
        end_x = self.x + self.size/2 * math.cos(self.rotation)
        end_y = self.y + self.size/2 * math.sin(self.rotation)
        pygame.draw.line(screen, (255, 255, 255),
                         (int(self.x), int(self.y)),
                         (int(end_x), int(end_y)), 2)

class GestureRecognizer:
    """Simple gesture recognition using path analysis"""

    @staticmethod
    def recognize_circle(path, threshold=0.7):
        """Recognize circular gesture using path curvature"""
        if len(path) < 10:
            return False

        # Calculate total path length and enclosed area
        total_length = 0.0
        signed_area = 0.0

        for i in range(1, len(path)):
            dx = path[i][0] - path[i-1][0]
            dy = path[i][1] - path[i-1][1]
            total_length += math.sqrt(dx*dx + dy*dy)

            # Calculate signed area using shoelace formula
            signed_area += (path[i-1][0] * path[i][1] - path[i][0] * path[i-1][1])

        if total_length == 0:
            return False

        area = abs(signed_area) / 2.0

        # Estimate radius from area
        estimated_radius = math.sqrt(area / math.pi)
        expected_circumference = 2 * math.pi * estimated_radius

        # Check if path length is close to expected circumference
        ratio = total_length / expected_circumference if expected_circumference > 0 else 0

        return 0.5 < ratio < 2.0 and area > 1000  # Minimum area threshold

    @staticmethod
    def recognize_line(path, threshold=0.8):
        """Recognize straight line gesture"""
        if len(path) < 5:
            return False

        # Calculate best fit line and measure deviation
        points = np.array(path)
        if len(points) < 2:
            return False

        # Linear regression
        x_mean = np.mean(points[:, 0])
        y_mean = np.mean(points[:, 1])

        numerator = np.sum((points[:, 0] - x_mean) * (points[:, 1] - y_mean))
        denominator = np.sum((points[:, 0] - x_mean) ** 2)

        if denominator == 0:
            return False

        slope = numerator / denominator
        intercept = y_mean - slope * x_mean

        # Calculate R-squared
        y_pred = slope * points[:, 0] + intercept
        ss_res = np.sum((points[:, 1] - y_pred) ** 2)
        ss_tot = np.sum((points[:, 1] - y_mean) ** 2)

        if ss_tot == 0:
            return True  # All points have same y value (horizontal line)

        r_squared = 1 - (ss_res / ss_tot)

        return r_squared > threshold

class MultiTouchClient:
    """Main Multi-Touch Client Application"""

    def __init__(self, width=1024, height=768, port=3333):
        pygame.init()

        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Multi-Touch TUIO Client - Praktikum 4&5")

        self.clock = pygame.time.Clock()
        self.running = True

        # TUIO data
        self.cursors = {}  # session_id -> TuioCursor
        self.active_cursors = set()

        # Objects to manipulate
        self.objects = [
            DrawableObject(200, 200, 60),
            DrawableObject(400, 300, 80),
            DrawableObject(600, 400, 70),
            DrawableObject(800, 200, 90)
        ]

        # Interaction state
        self.selected_objects = {}  # cursor_id -> object
        self.interaction_state = "idle"  # idle, translate, scale, rotate
        self.edit_mode = False  # Add this line to initialize edit_mode attribute

        self.simple_gesture_recognizer = GestureRecognizer()
        self.shape_recognizer = ShapeRecognizer()

        # Recognition results display
        self.recognized_shape = None
        self.recognition_time = 0
        self.shape_display_timeout = 3  # seconds

        # Multi-touch gesture tracking
        self.initial_distance = 0
        self.initial_angle = 0
        self.gesture_center = (0, 0)

        # Setup TUIO server
        self.setup_tuio_server(port)

        # Font for UI
        self.font = pygame.font.Font(None, 36)

    def setup_tuio_server(self, port):
        """Setup TUIO OSC server"""
        self.dispatcher = dispatcher.Dispatcher()
        self.dispatcher.map("/tuio/2Dcur", self.tuio_callback)

        self.server = ThreadingOSCUDPServer(("127.0.0.1", port), self.dispatcher)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        print(f"TUIO server listening on port {port}")

    def tuio_callback(self, unused_addr, *args):
        """Handle TUIO messages"""
        if len(args) < 1:
            return

        command = args[0]

        if command == "set" and len(args) >= 6:
            session_id = args[1]
            x = args[2] * self.width  # Convert normalized to screen coordinates
            y = (1.0 - args[3]) * self.height  # TUIO uses inverted Y
            x_vel = args[4] if len(args) > 4 else 0.0
            y_vel = args[5] if len(args) > 5 else 0.0
            acceleration = args[6] if len(args) > 6 else 0.0

            if session_id in self.cursors:
                self.cursors[session_id].update(x, y, x_vel, y_vel, acceleration)
            else:
                self.cursors[session_id] = TuioCursor(session_id, x, y)
                self.add_tuio_cursor(self.cursors[session_id])

        elif command == "alive":
            # Update active cursors list
            new_active = set(args[1:])

            # Remove cursors that are no longer active
            for session_id in list(self.cursors.keys()):
                if session_id not in new_active:
                    self.remove_tuio_cursor(self.cursors[session_id])
                    del self.cursors[session_id]

            self.active_cursors = new_active

    def add_tuio_cursor(self, cursor):
        """Handle new cursor (touch down)"""
        print(f"Touch down: ID {cursor.session_id} at ({cursor.x:.1f}, {cursor.y:.1f})")

        # Check if cursor touches any object
        for obj in self.objects:
            if obj.contains_point(cursor.x, cursor.y):
                obj.selected = True
                self.selected_objects[cursor.session_id] = obj
                # Store offset between cursor and object center for smooth dragging
                obj.drag_offset_x = obj.x - cursor.x
                obj.drag_offset_y = obj.y - cursor.y
                break

    def remove_tuio_cursor(self, cursor):
        """Handle cursor removal (touch up)"""
        print(f"Touch up: ID {cursor.session_id}")

        # Check for discrete gestures
        self.check_discrete_gestures(cursor)

        # Clean up selection
        if cursor.session_id in self.selected_objects:
            self.selected_objects[cursor.session_id].selected = False
            del self.selected_objects[cursor.session_id]

    def check_discrete_gestures(self, cursor):
        """Check for discrete gestures when cursor is removed"""
        path = list(cursor.path)
        
        if len(path) < 10:
            return
            
        # Try to recognize using the $1 recognizer first
        shape_name, confidence = self.shape_recognizer.recognize(path)
        
        if shape_name:
            print(f"Shape recognized: {shape_name} with confidence {confidence:.2f}")
            self.recognized_shape = shape_name
            self.recognition_time = time.time()
            
            # Only create/delete objects if edit mode is active
            if self.edit_mode:
                # Check for delete gesture (X shape)
                if shape_name == "x" or shape_name == "delete":
                    # Find object under the cursor to delete
                    for obj in list(self.objects):
                        if obj.contains_point(cursor.x, cursor.y):
                            self.objects.remove(obj)
                            print(f"Object deleted by delete gesture")
                            break
                else:
                    # Create a new object with the drawn shape
                    self.handle_shape_gesture(shape_name, cursor.x, cursor.y)
            return
            
        # Fall back to simple gesture recognition for basic shapes
        if self.simple_gesture_recognizer.recognize_circle(path):
            print("Circle gesture recognized!")
            self.recognized_shape = "circle (simple)"
            self.recognition_time = time.time()
            
            # Only create objects if edit mode is active
            if self.edit_mode:
                self.handle_circle_gesture(cursor.x, cursor.y)
                
        elif self.simple_gesture_recognizer.recognize_line(path):
            print("Line gesture recognized!")
            self.recognized_shape = "line (simple)" 
            self.recognition_time = time.time()
            
            # Only delete objects if edit mode is active
            if self.edit_mode:
                self.handle_line_gesture(path)

    def handle_shape_gesture(self, shape_name, x, y):
        """Handle recognized shape gestures"""
        # Create a new object with shape-specific properties
        if shape_name in ["triangle", "square", "rectangle", "pentagon", "hexagon", "circle", "star", "arrow"]:
            # Create new object with recognized shape
            new_obj = DrawableObject(x, y, 50, shape_type=shape_name)
            
            # Customize object color based on shape
            if shape_name == "triangle":
                new_obj.color = (255, 150, 0)  # Orange
            elif shape_name == "square":
                new_obj.color = (0, 200, 0)    # Green
            elif shape_name == "rectangle":
                new_obj.color = (0, 150, 255)  # Light blue
            elif shape_name == "pentagon":
                new_obj.color = (200, 0, 200)  # Purple
            elif shape_name == "hexagon":
                new_obj.color = (255, 255, 0)  # Yellow
            elif shape_name == "circle":
                new_obj.color = (255, 0, 0)    # Red
            elif shape_name == "star":
                new_obj.color = (255, 255, 100) # Light yellow
            elif shape_name == "arrow":
                new_obj.color = (100, 255, 100) # Light green
            
            self.objects.append(new_obj)
            print(f"Created new {shape_name} object")
        else:
            # For shapes without closed contours, just print a message
            print(f"Recognized {shape_name}, but it's not a closed shape that can be created")
    
    def handle_circle_gesture(self, x, y):
        """Handle circle gesture - create new circle object"""
        new_obj = DrawableObject(x, y, 50, shape_type="circle")
        new_obj.color = (255, 200, 100)  # Different color for gesture-created objects
        self.objects.append(new_obj)
        print("Created new circle object")

    def handle_line_gesture(self, path):
        """Handle line gesture - delete objects along the line"""
        objects_to_remove = []

        for obj in self.objects:
            for point in path:
                if obj.contains_point(point[0], point[1]):
                    objects_to_remove.append(obj)
                    break

        for obj in objects_to_remove:
            if obj in self.objects:
                self.objects.remove(obj)
                print(f"Object deleted by line gesture")

    def update_continuous_gestures(self):
        """Handle continuous multi-touch gestures"""
        active_cursor_list = [self.cursors[sid] for sid in self.active_cursors if sid in self.cursors]
        
        if not active_cursor_list:
            return
            
        # Check if any cursor is selecting an object
        selected_obj = None
        for cursor_id in self.selected_objects:
            if cursor_id in self.active_cursors:
                selected_obj = self.selected_objects[cursor_id]
                break
                
        # Single touch logic
        if len(active_cursor_list) == 1:
            cursor = active_cursor_list[0]
            if cursor.session_id in self.selected_objects:
                obj = self.selected_objects[cursor.session_id]
                # Direct position-based movement for smooth dragging
                obj.x = cursor.x + obj.drag_offset_x
                obj.y = cursor.y + obj.drag_offset_y
            
        # Two touch logic - handles both object manipulation and background manipulation
        elif len(active_cursor_list) == 2:
            cursor1, cursor2 = active_cursor_list[0], active_cursor_list[1]
            
            # Calculate center point between two touches
            center_x = (cursor1.x + cursor2.x) / 2
            center_y = (cursor1.y + cursor2.y) / 2
            
            # Calculate distance and angle between touches
            dx = cursor2.x - cursor1.x
            dy = cursor2.y - cursor1.y
            current_distance = math.sqrt(dx*dx + dy*dy)
            current_angle = math.atan2(dy, dx)
            
            # Initialize values if we just started a gesture
            if self.interaction_state == "idle":
                self.initial_distance = current_distance
                self.initial_angle = current_angle
                self.gesture_center = (center_x, center_y)
                self.interaction_state = "multi_touch"
            
            # Continue gesture
            elif self.interaction_state == "multi_touch":
                # Determine which objects to transform
                objects_to_transform = []
                
                # If an object is selected, only transform that object
                if selected_obj is not None:
                    objects_to_transform = [selected_obj]
                    transform_center = (selected_obj.x, selected_obj.y)  # Use object center
                else:
                    # Otherwise transform all objects (background manipulation)
                    objects_to_transform = self.objects
                    transform_center = (center_x, center_y)  # Use touch center
                
                # Calculate scale factor
                if self.initial_distance > 0:
                    scale_factor = current_distance / self.initial_distance
                    
                    # Apply scaling if change is significant
                    if abs(scale_factor - 1.0) > 0.01:  # More sensitive threshold
                        for obj in objects_to_transform:
                            obj.scale(scale_factor, transform_center[0], transform_center[1])
                        self.initial_distance = current_distance
                # Calculate rotation
                angle_diff = current_angle - self.initial_angle
                
                # Apply rotation if change is significant
                if abs(angle_diff) > 0.01:  # More sensitive threshold
                    for obj in objects_to_transform:
                        obj.rotate(angle_diff, transform_center[0], transform_center[1])
                    self.initial_angle = current_angle
        
        # Reset state when not in multi-touch
        else:
            if self.interaction_state == "multi_touch":
                self.interaction_state = "idle"

    def draw_ui(self):
        """Draw user interface elements"""
        # Instructions
        instructions = [
            f"• Press 'E' to activate edit mode, 'Q' to deactivate",
            f"• Edit mode: {'ACTIVE' if self.edit_mode else 'INACTIVE'}",
            f"Active touches: {len(self.active_cursors)}",
            f"Objects: {len(self.objects)}"
        ]

        y_offset = 10
        for instruction in instructions:
            text = self.font.render(instruction, True, (255, 255, 255))
            self.screen.blit(text, (10, y_offset))
            y_offset += 30
            
        # Display recognized shape
        if self.recognized_shape and time.time() - self.recognition_time < self.shape_display_timeout:
            text = self.font.render(f"Recognized: {self.recognized_shape}", True, (255, 255, 0))
            self.screen.blit(text, (self.width - 350, 10))
            
        # Display edit mode status more prominently
        if self.edit_mode:
            mode_text = self.font.render("EDIT MODE ACTIVE", True, (0, 255, 0))
            self.screen.blit(mode_text, (self.width - 350, 50))

    def draw_cursors(self):
        """Draw current touch points and their paths"""
        for cursor in self.cursors.values():
            # Draw cursor position
            pygame.draw.circle(self.screen, (255, 0, 0),
                               (int(cursor.x), int(cursor.y)), 10)

            # Draw cursor ID
            text = self.font.render(str(cursor.session_id), True, (255, 255, 0))
            self.screen.blit(text, (cursor.x + 15, cursor.y - 15))

            # Draw path for gesture recognition
            if len(cursor.path) > 1:
                path_points = [(int(p[0]), int(p[1])) for p in cursor.path]
                if len(path_points) > 1:
                    pygame.draw.lines(self.screen, (100, 100, 255), False, path_points, 2)

    def run(self):
        """Main application loop"""
        print("Multi-Touch Client started. Use your TUIO tracker to interact!")
        print("Press 'E' to enable edit mode, 'Q' to disable edit mode")

        while self.running:
            # Handle pygame events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key == pygame.K_c:
                        # Clear all objects
                        self.objects.clear()
                        print("All objects cleared")
                    elif event.key == pygame.K_e:
                        # Enable edit mode
                        self.edit_mode = True
                        print("Edit mode activated: Shape creation and deletion enabled")
                    elif event.key == pygame.K_q:
                        # Disable edit mode
                        self.edit_mode = False
                        print("Edit mode deactivated")

            # Update continuous gestures
            self.update_continuous_gestures()

            # Clear screen
            self.screen.fill((30, 30, 30))

            # Draw objects
            for obj in self.objects:
                obj.draw(self.screen)

            # Draw touch cursors and paths
            self.draw_cursors()

            # Draw UI
            self.draw_ui()

            # Update display
            pygame.display.flip()
            self.clock.tick(60)

        # Cleanup
        self.server.shutdown()
        pygame.quit()

if __name__ == "__main__":
    # Create and run the multi-touch client
    client = MultiTouchClient(width=1024, height=768, port=3333)
    client.run()