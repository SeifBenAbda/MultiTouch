import pygame
import math
import time
from pythonosc import dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
import threading
from collections import deque
import numpy as np
from gesture_recognizer import ShapeRecognizer

import json
import os
from datetime import datetime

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
        self.text = ""
        self.border_width = 2
        self.border_color = (255, 255, 255)
        self.z_index = 0  # For layering
        self.font = pygame.font.Font(None, 24)
        self.node_id = str(int(time.time() * 1000))[-8:]  # Add a simple unique ID
        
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
        
        # Scale the points that define the shape
        if self.shape_type != "circle" and self.points:
            new_points = []
            for px, py in self.points:
                # Scale each point
                new_points.append((px * factor, py * factor))
            self.points = new_points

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
        # Draw text if any
        if self.text:
            font = getattr(self, 'font', pygame.font.Font(None, 24))
            text_surface = font.render(self.text, True, (255, 255, 255))
            text_rect = text_surface.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(text_surface, text_rect)
            
        # Draw border if selected with border_width
        if self.selected:
            if self.shape_type == "circle":
                pygame.draw.circle(screen, self.border_color, 
                                (int(self.x), int(self.y)), 
                                int(self.size + self.border_width), 
                                self.border_width)
            else:
                # Calculate border points
                # ...existing transformation code...
                if len(transformed_points) >= 3:
                    pygame.draw.polygon(screen, self.border_color, 
                                    transformed_points, 
                                    self.border_width)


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

class MindMapNode(DrawableObject):
    """Extended drawable object with mind mapping functionality"""
    def __init__(self, x, y, size=50, shape_type="circle", text=""):
        super().__init__(x, y, size, shape_type)
        self.text = text
        self.connections = []  # List of (node, connection_style) tuples
        self.node_id = str(int(time.time() * 1000))[-8:]  # Simple unique ID
        
    def draw(self, screen):
        # First draw connections
        for connected_node, style in self.connections:
            if connected_node in self.connections:  # Avoid circular references
                continue
                
            # Draw connection line
            line_color = (180, 180, 180)
            if style == "important":
                line_color = (255, 100, 100)
                line_width = 3
            elif style == "related":
                line_color = (100, 100, 255)
                line_width = 2
            else:
                line_width = 1
                
            pygame.draw.line(
                screen, 
                line_color,
                (int(self.x), int(self.y)),
                (int(connected_node.x), int(connected_node.y)),
                line_width
            )
            
            # Draw direction arrow
            mid_x = (self.x + connected_node.x) / 2
            mid_y = (self.y + connected_node.y) / 2
            
            # Calculate arrow direction
            dx = connected_node.x - self.x
            dy = connected_node.y - self.y
            angle = math.atan2(dy, dx)
            
            # Draw arrowhead
            arrow_size = 10
            pygame.draw.polygon(screen, line_color, [
                (mid_x, mid_y),
                (mid_x - arrow_size * math.cos(angle - 0.5), 
                 mid_y - arrow_size * math.sin(angle - 0.5)),
                (mid_x - arrow_size * math.cos(angle + 0.5), 
                 mid_y - arrow_size * math.sin(angle + 0.5))
            ])
        
        # Then draw the node itself
        super().draw(screen)
        
        # Draw the text
        if self.text:
            text_font = pygame.font.Font(None, 24)
            text_surface = text_font.render(self.text, True, (0, 0, 0))
            text_rect = text_surface.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(text_surface, text_rect)
            
    def connect_to(self, other_node, style="normal"):
        """Create a connection between this node and another node"""
        if other_node not in [conn[0] for conn in self.connections]:
            self.connections.append((other_node, style))
            return True
        return False
        
    def disconnect_from(self, other_node):
        """Remove connection to another node"""
        for i, (node, _) in enumerate(self.connections):
            if node == other_node:
                del self.connections[i]
                return True
        return False
    
class MindMapTheme:
    """Theme manager for the mind mapping application"""
    def __init__(self):
        # Color palette
        self.background = (30, 40, 50)  # Dark blue-gray
        self.primary = (41, 128, 185)   # Blue
        self.secondary = (46, 204, 113) # Green
        self.accent = (241, 196, 15)    # Yellow
        self.light = (236, 240, 241)    # Light gray
        self.dark = (52, 73, 94)        # Dark blue-gray
        
        # Node colors based on type
        self.node_colors = {
            "main": (231, 76, 60),     # Red for main ideas
            "sub": (52, 152, 219),     # Blue for sub-ideas
            "detail": (46, 204, 113),  # Green for details
            "question": (155, 89, 182) # Purple for questions
        }
        
        # Initialize fonts
        self.title_font = pygame.font.Font(None, 48)
        self.heading_font = pygame.font.Font(None, 36)
        self.body_font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 18)
        
    def draw_logo(self, screen, x, y, size=100):
        """Draw the application logo"""
        # Draw a stylized "M" for Mind Map
        points = [
            (x - size/2, y + size/2),  # Bottom left
            (x - size/4, y - size/2),  # Top left
            (x, y),                    # Middle
            (x + size/4, y - size/2),  # Top right
            (x + size/2, y + size/2)   # Bottom right
        ]
        
        # Draw outer shape
        pygame.draw.polygon(screen, self.primary, points, 0)
        
        # Draw inner highlight
        inner_points = []
        for px, py in points:
            inner_points.append((
                px * 0.8 + x * 0.2, 
                py * 0.8 + y * 0.2
            ))
        pygame.draw.polygon(screen, self.accent, inner_points, 0)
        
        # Draw text
        text = self.heading_font.render("MindTouch", True, self.light)
        screen.blit(text, (x - text.get_width()/2, y + size/2 + 10))
        
    def create_button(self, screen, text, x, y, width=200, height=50, action=None, active=True):
        """Create a themed button"""
        color = self.primary if active else self.dark
        hover_color = self.secondary if active else self.dark
        
        mouse_pos = pygame.mouse.get_pos()
        mouse_click = pygame.mouse.get_pressed()[0]
        
        # Check for hover
        if x <= mouse_pos[0] <= x + width and y <= mouse_pos[1] <= y + height:
            pygame.draw.rect(screen, hover_color, (x, y, width, height), 0, 5)
            if mouse_click and action and active:
                action()
        else:
            pygame.draw.rect(screen, color, (x, y, width, height), 0, 5)
            
        # Button text
        text_surf = self.body_font.render(text, True, self.light)
        text_rect = text_surf.get_rect(center=(x + width/2, y + height/2))
        screen.blit(text_surf, text_rect)
        
    def draw_welcome_screen(self, screen, start_action=None):
        """Draw welcome screen with logo and options"""
        screen.fill(self.background)
        
        width, height = screen.get_size()
        
        # Draw logo
        self.draw_logo(screen, width/2, height/4, 150)
        
        # Title
        title = self.title_font.render("Interactive Mind Mapping", True, self.light)
        screen.blit(title, (width/2 - title.get_width()/2, height/2 - 50))
        
        # Subtitle
        subtitle = self.heading_font.render("Create, Connect, Collaborate", True, self.accent)
        screen.blit(subtitle, (width/2 - subtitle.get_width()/2, height/2))
        
        # Instructions
        instructions = [
            "• Draw shapes to create nodes",
            "• Connect ideas with long-press + drag",
            "• Three-finger tap for node options",
            "• Pinch to zoom, rotate with two fingers",
            "• Press 'E' to enter edit mode, 'Q' to exit"
        ]
        
        y_offset = height/2 + 80
        for line in instructions:
            text = self.body_font.render(line, True, self.light)
            screen.blit(text, (width/2 - text.get_width()/2, y_offset))
            y_offset += 35
            
        # Start button - now with the action parameter
        button_width = 200
        button_height = 60
        self.create_button(
            screen, 
            "Start Mapping", 
            width/2 - button_width/2, 
            height - 150,
            button_width,
            button_height,
            start_action  # Pass the action function
        )

# Add this class before your MultiTouchClient class

class Button:
    def __init__(self, x, y, width, height, text, action, color=(100, 100, 100)):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.action = action
        self.color = color
        self.hover = False
        self.last_click_time = 0 
        
    def draw(self, screen, font):
        # Draw button background
        color = (120, 120, 120) if self.hover else self.color
        pygame.draw.rect(screen, color, self.rect)
        pygame.draw.rect(screen, (200, 200, 200), self.rect, 2)
        
        # Draw text
        text_surf = font.render(self.text, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
        
    def check_hover(self, pos):
        self.hover = self.rect.collidepoint(pos)
        return self.hover
        
    def handle_click(self):
            """Handle button click with debounce"""
            current_time = time.time()
            if self.hover and current_time - self.last_click_time > 0.3:  # 300ms debounce
                self.last_click_time = current_time
                if self.action:
                    self.action()
                    return True
            return False
    
class MultiTouchClient:
    """Main Multi-Touch Client Application"""

    def __init__(self, width=1024, height=768, port=3333):
        pygame.init()

        self.tap_positions = {}  # session_id -> (x, y, time)
        self.context_menu_active = False
        self.context_menu_position = (0, 0)
        self.context_menu_target = None
        self.connection_mode_active = False
        self.connection_source = None
        self.connection_start_time = 0
        self.connection_in_progress = False
        self.long_press_threshold = 2  # seconds
        self.connection_style = "normal"  # Default connection style
           # Theme
        self.theme = MindMapTheme()
        self.show_welcome = True
        self.mapping_started = False

        self.grid_size = 20
        self.snap_to_grid = False
        self.show_grid = False

        self.history = []
        self.redo_stack = []
        self.max_history = 20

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
            MindMapNode(200, 200, 60, "circle"),
            MindMapNode(400, 300, 80, "triangle"),
            MindMapNode(600, 400, 70, "rectangle"),
            MindMapNode(800, 200, 90, "star",)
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

    def setup_ui(self):
        button_width = 120
        button_height = 40
        button_margin = 10
        start_y = self.height - 50
        
        self.buttons = [
            Button(10, start_y, button_width, button_height, 
                "Save", lambda: self.save_project()),
            Button(10 + button_width + button_margin, start_y, button_width, button_height,
                "Load", self.show_load_dialog),
            Button(10 + (button_width + button_margin) * 2, start_y, button_width, button_height,
                "Export", lambda: self.export_to_image()),
            Button(10 + (button_width + button_margin) * 3, start_y, button_width, button_height,
                "Connect: Off", self.toggle_connection_mode, color=(100, 100, 150))
        ]
        
    def toggle_grid(self):
        self.show_grid = not self.show_grid
        self.buttons[3].text = "Grid: " + ("On" if self.show_grid else "Off")
        

    def show_load_dialog(self):
        # Simple implementation - could be enhanced with a proper file browser
        print("Available projects:")
        projects = os.listdir("saved_projects")
        for i, project in enumerate(projects):
            print(f"{i+1}: {project}")
        
        # In a real application, you'd have a UI for this
        # For now, we'll just print instructions to the console
        print("Enter project number in console to load")

    def export_to_image(self, filename=None):
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"canvas_{timestamp}.png"
        
        # Create export directory if it doesn't exist
        os.makedirs("exports", exist_ok=True)
        
        # Create a clean surface for export (without UI elements)
        export_surface = pygame.Surface((self.width, self.height))
        export_surface.fill((30, 30, 30))  # Background color
        
        # Draw only objects, no UI
        for obj in sorted(self.objects, key=lambda x: x.z_index):
            obj.draw(export_surface)
        
        # Save to file
        pygame.image.save(export_surface, f"exports/{filename}")
        print(f"Canvas exported as {filename}")
        return filename

    def toggle_connection_mode(self):
        """Toggle whether connection creation via long press is enabled"""
        self.connection_mode_active = not self.connection_mode_active
        
        print(f"Connection mode {'activated' if self.connection_mode_active else 'deactivated'}")
        
        # Update the button text and color to reflect the new state
        if hasattr(self, 'buttons') and len(self.buttons) >= 4:
            connect_button = self.buttons[3]
            connect_button.text = f"Connect: {'On' if self.connection_mode_active else 'Off'}"
            connect_button.color = (100, 200, 100) if self.connection_mode_active else (100, 100, 150)
        
    # Add to MultiTouchClient class
    def save_project(self, filename=None):
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"project_{timestamp}.json"
        
        # Create save directory if it doesn't exist
        os.makedirs("saved_projects", exist_ok=True)
        
        # Serialize objects
        project_data = []
        for obj in self.objects:
            obj_data = {
                "x": obj.x,
                "y": obj.y,
                "size": obj.size,
                "shape_type": obj.shape_type,
                "color": obj.color,
                "rotation": obj.rotation,
                "text": obj.text if hasattr(obj, "text") else "",
                "z_index": obj.z_index if hasattr(obj, "z_index") else 0
            }
            project_data.append(obj_data)
        
        # Save to file
        with open(f"saved_projects/{filename}", 'w') as f:
            json.dump(project_data, f)
        
        print(f"Project saved as {filename}")
        return filename

    def load_project(self, filename):
        try:
            with open(f"saved_projects/{filename}", 'r') as f:
                project_data = json.load(f)
            
            # Clear current objects
            self.objects.clear()
            
            # Create objects from saved data
            for obj_data in project_data:
                new_obj = DrawableObject(
                    obj_data["x"], 
                    obj_data["y"], 
                    obj_data["size"], 
                    obj_data["shape_type"]
                )
                new_obj.color = tuple(obj_data["color"])
                new_obj.rotation = obj_data["rotation"]
                if "text" in obj_data:
                    new_obj.text = obj_data["text"]
                if "z_index" in obj_data:
                    new_obj.z_index = obj_data["z_index"]
                
                self.objects.append(new_obj)
            
            print(f"Project {filename} loaded successfully")
            return True
        except Exception as e:
            print(f"Error loading project: {e}")
            return False

    def check_for_long_press(self):
        current_time = time.time()
        for session_id, cursor in self.cursors.items():
            # Check if cursor is relatively stationary
            if session_id in self.selected_objects:
                obj = self.selected_objects[session_id]
                if isinstance(obj, MindMapNode):  # Ensure we're dealing with a mind map node
                    if not hasattr(cursor, 'press_start_time'):
                        cursor.press_start_time = current_time
                        
                    # If finger hasn't moved much and we've exceeded threshold
                    if (current_time - cursor.press_start_time > self.long_press_threshold and 
                        abs(cursor.x_vel) < 0.01 and abs(cursor.y_vel) < 0.01):
                        
                        # Check if connection mode is active
                        if not self.connection_mode_active:
                            # Skip connection creation when mode is off
                            cursor.press_start_time = 0
                            continue
                        
                        # Visual feedback
                        print(f"Long press detected on node {obj.node_id}")
                        
                        # Start connection
                        self.connection_source = obj
                        self.connection_in_progress = True
                        self.connection_start_time = current_time
                        
                        # Reset to prevent multiple triggers
                        cursor.press_start_time = 0

    def check_three_finger_swipe(self):
        """Detect three-finger swipe gestures for undo/redo"""
        # Count active cursors that have been moving (not just taps)
        moving_cursors = []
        
        for sid in self.active_cursors:
            if sid in self.cursors:
                cursor = self.cursors[sid]
                if len(cursor.path) >= 10:  # Need some significant movement
                    moving_cursors.append(cursor)
        
        # We need exactly three moving cursors
        if len(moving_cursors) != 3:
            return False
            
        # Calculate average direction of movement for each cursor
        directions = []
        for cursor in moving_cursors:
            path = list(cursor.path)
            start_x, start_y = path[0]
            end_x, end_y = path[-1]
            dx = end_x - start_x
            dy = end_y - start_y
            
            # Only consider significant horizontal movements
            if abs(dx) > 100 and abs(dx) > abs(dy) * 2:  # Primarily horizontal movement
                directions.append("right" if dx > 0 else "left")
                
        # If we have 3 directions and they're all the same
        if len(directions) == 3 and all(d == directions[0] for d in directions):
            if directions[0] == "left":
                return self.undo()
            elif directions[0] == "right":
                return self.redo()
                
        return False

    def record_state(self):
        """Save current state for undo"""
        # Simple serialization of current state
        state = []
        for obj in self.objects:
            obj_data = {
                "x": obj.x,
                "y": obj.y,
                "size": obj.size,
                "shape_type": obj.shape_type,
                "color": obj.color,
                "rotation": obj.rotation,
                "text": getattr(obj, "text", ""),
                "z_index": getattr(obj, "z_index", 0)
            }
            state.append(obj_data)
        
        self.history.append(state)
        if len(self.history) > self.max_history:
            self.history.pop(0)
        self.redo_stack.clear()  # Clear redo stack when new action is performed

    def undo(self):
        if not self.history:
            print("Nothing to undo")
            return False
        
        # Save current state for redo
        current_state = []
        for obj in self.objects:
            obj_data = {
                "x": obj.x,
                "y": obj.y,
                "size": obj.size,
                "shape_type": obj.shape_type,
                "color": obj.color,
                "rotation": obj.rotation,
                "text": getattr(obj, "text", ""),
                "z_index": getattr(obj, "z_index", 0)
            }
            current_state.append(obj_data)
        self.redo_stack.append(current_state)
        
        # Restore previous state
        previous_state = self.history.pop()
        self.objects.clear()
        
        for obj_data in previous_state:
            new_obj = DrawableObject(
                obj_data["x"], 
                obj_data["y"], 
                obj_data["size"], 
                obj_data["shape_type"]
            )
            new_obj.color = obj_data["color"]
            new_obj.rotation = obj_data["rotation"]
            if "text" in obj_data:
                new_obj.text = obj_data["text"]
            if "z_index" in obj_data:
                new_obj.z_index = obj_data["z_index"]
            self.objects.append(new_obj)
            
        print("Undo successful")
        return True

    
    def show_object_properties(self, obj):
        """Show dialog to edit object properties"""
        # In a real application, this would be a UI dialog
        # For now, we'll just print to console and modify a property
        print(f"Object properties: {obj.shape_type}, size: {obj.size}")
        
        # Simulate changing a property (in a real app, this would be from the UI)
        new_color = (
            (obj.color[0] + 50) % 255,
            (obj.color[1] + 100) % 255,
            (obj.color[2] + 150) % 255
        )
        obj.color = new_color
        print(f"Changed color to {new_color}")

    def redo(self):
        if not self.redo_stack:
            print("Nothing to redo")
            return False
            
        # Save current state for undo
        current_state = []
        for obj in self.objects:
            obj_data = {
                "x": obj.x,
                "y": obj.y,
                "size": obj.size,
                "shape_type": obj.shape_type,
                "color": obj.color,
                "rotation": obj.rotation,
                "text": getattr(obj, "text", ""),
                "z_index": getattr(obj, "z_index", 0)
            }
            current_state.append(obj_data)
        self.history.append(current_state)
        
        # Restore redo state
        redo_state = self.redo_stack.pop()
        self.objects.clear()
        
        for obj_data in redo_state:
            new_obj = DrawableObject(
                obj_data["x"], 
                obj_data["y"], 
                obj_data["size"], 
                obj_data["shape_type"]
            )
            new_obj.color = obj_data["color"]
            new_obj.rotation = obj_data["rotation"]
            if "text" in obj_data:
                new_obj.text = obj_data["text"]
            if "z_index" in obj_data:
                new_obj.z_index = obj_data["z_index"]
            self.objects.append(new_obj)
            
        print("Redo successful")
        return True

    def draw_context_menu(self):
        """Draw the context menu for the selected object"""
        if not self.context_menu_active or not self.context_menu_target:
            return
            
        x, y = self.context_menu_position
        
        # Background
        menu_width = 200
        menu_height = 240
        pygame.draw.rect(
            self.screen,
            self.theme.dark,
            (x - menu_width/2, y - menu_height/2, menu_width, menu_height),
            0,
            10
        )
        
        # Border
        pygame.draw.rect(
            self.screen,
            self.theme.primary,
            (x - menu_width/2, y - menu_height/2, menu_width, menu_height),
            2,
            10
        )
        
        # Title
        title = self.theme.heading_font.render("Node Options", True, self.theme.light)
        self.screen.blit(
            title, 
            (x - title.get_width()/2, y - menu_height/2 + 20)
        )
        
        # Options
        options = [
            ("Change Color", lambda: self.cycle_node_color(self.context_menu_target)),
            ("Change Shape", lambda: self.cycle_node_shape(self.context_menu_target)),
            ("Delete Node", lambda: self.delete_node(self.context_menu_target)),
            ("Clear Connections", lambda: self.clear_connections(self.context_menu_target))
        ]
        
        button_y = y - menu_height/2 + 70
        for text, action in options:
            self.theme.create_button(
                self.screen,
                text,
                x - menu_width/2 + 20,
                button_y,
                menu_width - 40,
                30,
                action
            )
            button_y += 40
        
        # Close button
        close_button = self.theme.body_font.render("×", True, self.theme.light)
        close_rect = close_button.get_rect(
            center=(x + menu_width/2 - 20, y - menu_height/2 + 20)
        )
        self.screen.blit(close_button, close_rect)
        
        # Check if close button is clicked
        mouse_pos = pygame.mouse.get_pos()
        mouse_click = pygame.mouse.get_pressed()[0]
        if close_rect.collidepoint(mouse_pos) and mouse_click:
            self.context_menu_active = False


    def cycle_node_color(self, node):
        """Open a color palette for selecting node color"""
        print(f"Opening color palette for node {node.node_id}")
        
        # Define color palette
        colors = [
            (255, 0, 0), (255, 128, 0), (255, 255, 0), (128, 255, 0),  # Red to Green
            (0, 255, 0), (0, 255, 128), (0, 255, 255), (0, 128, 255),  # Green to Blue
            (0, 0, 255), (128, 0, 255), (255, 0, 255), (255, 0, 128),  # Blue to Red
            (255, 255, 255), (200, 200, 200), (150, 150, 150),         # White to Gray
            (100, 100, 100), (50, 50, 50), (0, 0, 0)                   # Gray to Black
        ]
        
        # Store original color in case user cancels
        original_color = node.color if hasattr(node, 'color') else (255, 0, 0)
        
        # Color palette dimensions
        palette_width = 320
        palette_height = 220
        cell_size = 40
        cols = 6
        rows = 3
        
        # Center palette on screen
        palette_x = self.width // 2 - palette_width // 2
        palette_y = self.height // 2 - palette_height // 2
        
        # Main color selection loop
        selecting_color = True
        
        while selecting_color and self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    selecting_color = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        # Cancel color selection
                        print("Cancelled color selection")
                        node.color = original_color
                        selecting_color = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left click
                        mouse_pos = pygame.mouse.get_pos()
                        palette_rect = pygame.Rect(palette_x, palette_y, palette_width, palette_height)
                        
                        # Check if click is outside palette to close it
                        if not palette_rect.collidepoint(mouse_pos):
                            selecting_color = False
                            continue
                        
                        # Check if a color was clicked
                        for i, color in enumerate(colors):
                            row = i // cols
                            col = i % cols
                            
                            color_rect = pygame.Rect(
                                palette_x + col * cell_size + 20,
                                palette_y + row * cell_size + 60,
                                cell_size - 4,
                                cell_size - 4
                            )
                            
                            if color_rect.collidepoint(mouse_pos):
                                print(f"Selected color: {color}")
                                node.color = color
                                selecting_color = False
                                break
                                
                        # Check for OK/Cancel buttons
                        ok_button = pygame.Rect(palette_x + 60, palette_y + palette_height - 50, 80, 30)
                        cancel_button = pygame.Rect(palette_x + palette_width - 140, palette_y + palette_height - 50, 80, 30)
                        
                        if ok_button.collidepoint(mouse_pos):
                            selecting_color = False
                        elif cancel_button.collidepoint(mouse_pos):
                            node.color = original_color
                            selecting_color = False
            
            # Redraw everything
            self.screen.fill((30, 30, 30))
            
            # Draw all objects
            for obj in self.objects:
                obj.draw(self.screen)
            
            # Draw color palette background
            palette_rect = pygame.Rect(palette_x, palette_y, palette_width, palette_height)
            pygame.draw.rect(self.screen, (60, 60, 60), palette_rect)
            pygame.draw.rect(self.screen, (200, 200, 200), palette_rect, 2)
            
            # Draw title
            title_font = pygame.font.Font(None, 32)
            title = title_font.render("Select Node Color", True, (255, 255, 255))
            title_rect = title.get_rect(midtop=(palette_rect.centerx, palette_rect.top + 15))
            self.screen.blit(title, title_rect)
            
            # Draw color options
            for i, color in enumerate(colors):
                row = i // cols
                col = i % cols
                
                color_rect = pygame.Rect(
                    palette_x + col * cell_size + 20,
                    palette_y + row * cell_size + 60,
                    cell_size - 4,
                    cell_size - 4
                )
                
                # Draw color square
                pygame.draw.rect(self.screen, color, color_rect)
                pygame.draw.rect(self.screen, (255, 255, 255), color_rect, 1)
                
                # Highlight selected color
                if color == node.color:
                    pygame.draw.rect(self.screen, (255, 255, 255), color_rect.inflate(4, 4), 2)
            
            # Draw buttons
            ok_button = pygame.Rect(palette_x + 60, palette_y + palette_height - 50, 80, 30)
            cancel_button = pygame.Rect(palette_x + palette_width - 140, palette_y + palette_height - 50, 80, 30)
            
            pygame.draw.rect(self.screen, (80, 120, 80), ok_button)
            pygame.draw.rect(self.screen, (120, 80, 80), cancel_button)
            
            # Draw button text
            button_font = pygame.font.Font(None, 24)
            ok_text = button_font.render("OK", True, (255, 255, 255))
            cancel_text = button_font.render("Cancel", True, (255, 255, 255))
            
            self.screen.blit(ok_text, (ok_button.centerx - ok_text.get_width() // 2, 
                                    ok_button.centery - ok_text.get_height() // 2))
            self.screen.blit(cancel_text, (cancel_button.centerx - cancel_text.get_width() // 2, 
                                        cancel_button.centery - cancel_text.get_height() // 2))
            
            pygame.display.flip()
            self.clock.tick(60)
        
        # Reset context menu after color selection
        self.context_menu_active = False

    def cycle_node_shape(self, node):
        """Open a shape selection dialog with previews"""
        print(f"Opening shape selection for node {node.node_id}")
        
        # Define available shapes with names and point generation functions
        shapes = [
            {"name": "Circle", "type": "circle", "preview": lambda x, y, s: pygame.draw.circle(self.screen, (255, 255, 255), (x, y), s)},
            {"name": "Square", "type": "rectangle", "preview": lambda x, y, s: pygame.draw.rect(self.screen, (255, 255, 255), (x-s, y-s, 2*s, 2*s))},
            {"name": "Triangle", "type": "triangle", "preview": lambda x, y, s: pygame.draw.polygon(self.screen, (255, 255, 255), [(x, y-s), (x-s, y+s), (x+s, y+s)])},
            {"name": "Star", "type": "star", "preview": lambda x, y, s: self._draw_star(x, y, s)},
            {"name": "Diamond", "type": "diamond", "preview": lambda x, y, s: pygame.draw.polygon(self.screen, (255, 255, 255), [(x, y-s), (x+s, y), (x, y+s), (x-s, y)])}
        ]
        
        # Store original shape in case user cancels
        original_shape_type = node.shape_type if hasattr(node, 'shape_type') else "circle"
        
        # Shape dialog dimensions
        dialog_width = 500
        dialog_height = 240
        preview_size = 40
        
        # Center dialog on screen
        dialog_x = self.width // 2 - dialog_width // 2
        dialog_y = self.height // 2 - dialog_height // 2
        
        # Main shape selection loop
        selecting_shape = True
        
        while selecting_shape and self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    selecting_shape = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        # Cancel shape selection
                        print("Cancelled shape selection")
                        node.shape_type = original_shape_type
                        node.generate_shape_points()  # Regenerate the points based on original shape
                        selecting_shape = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left click
                        mouse_pos = pygame.mouse.get_pos()
                        dialog_rect = pygame.Rect(dialog_x, dialog_y, dialog_width, dialog_height)
                        
                        # Check if click is outside dialog to close it
                        if not dialog_rect.collidepoint(mouse_pos):
                            selecting_shape = False
                            continue
                        
                        # Check if a shape was clicked
                        shape_clicked = False
                        for i, shape in enumerate(shapes):
                            shape_rect = pygame.Rect(
                                dialog_x + 100,
                                dialog_y + 60 + i * 35,
                                dialog_width - 200,
                                30
                            )
                            
                            if shape_rect.collidepoint(mouse_pos):
                                print(f"Selected shape: {shape['name']}")
                                node.shape_type = shape['type']
                                node.generate_shape_points()  # Regenerate the points based on new shape
                                selecting_shape = False
                                shape_clicked = True
                                break
                                
                        # Check for OK/Cancel buttons
                        ok_button = pygame.Rect(dialog_x + 60, dialog_y + dialog_height - 50, 80, 30)
                        cancel_button = pygame.Rect(dialog_x + dialog_width - 140, dialog_y + dialog_height - 50, 80, 30)
                        
                        if ok_button.collidepoint(mouse_pos):
                            selecting_shape = False
                        elif cancel_button.collidepoint(mouse_pos):
                            node.shape_type = original_shape_type
                            node.generate_shape_points()  # Regenerate the points based on original shape
                            selecting_shape = False
            
            # Redraw everything
            self.screen.fill((30, 30, 30))
            
            # Draw all objects
            for obj in self.objects:
                obj.draw(self.screen)
            
            # Draw shape dialog background
            dialog_rect = pygame.Rect(dialog_x, dialog_y, dialog_width, dialog_height)
            pygame.draw.rect(self.screen, (60, 60, 60), dialog_rect)
            pygame.draw.rect(self.screen, (200, 200, 200), dialog_rect, 2)
            
            # Draw title
            title_font = pygame.font.Font(None, 32)
            title = title_font.render("Select Node Shape", True, (255, 255, 255))
            title_rect = title.get_rect(midtop=(dialog_rect.centerx, dialog_rect.top + 15))
            self.screen.blit(title, title_rect)
            
            # Draw shape options
            shape_font = pygame.font.Font(None, 24)
            for i, shape in enumerate(shapes):
                shape_rect = pygame.Rect(
                    dialog_x + 100,
                    dialog_y + 60 + i * 35,
                    dialog_width - 200,
                    30
                )
                
                # Highlight if this is the selected shape
                if shape['type'] == node.shape_type:
                    pygame.draw.rect(self.screen, (80, 80, 100), shape_rect)
                    pygame.draw.rect(self.screen, (200, 200, 255), shape_rect, 1)
                
                # Draw shape name
                text = shape_font.render(shape['name'], True, (255, 255, 255))
                self.screen.blit(text, (shape_rect.left + 40, shape_rect.centery - text.get_height() // 2))
                
                # Draw shape preview
                preview_x = shape_rect.left + 20
                preview_y = shape_rect.centery
                shape['preview'](preview_x, preview_y, preview_size // 3)
            
            # Draw buttons
            ok_button = pygame.Rect(dialog_x + 60, dialog_y + dialog_height - 50, 80, 30)
            cancel_button = pygame.Rect(dialog_x + dialog_width - 140, dialog_y + dialog_height - 50, 80, 30)
            
            pygame.draw.rect(self.screen, (80, 120, 80), ok_button)
            pygame.draw.rect(self.screen, (120, 80, 80), cancel_button)
            
            # Draw button text
            button_font = pygame.font.Font(None, 24)
            ok_text = button_font.render("OK", True, (255, 255, 255))
            cancel_text = button_font.render("Cancel", True, (255, 255, 255))
            
            self.screen.blit(ok_text, (ok_button.centerx - ok_text.get_width() // 2, 
                                    ok_button.centery - ok_text.get_height() // 2))
            self.screen.blit(cancel_text, (cancel_button.centerx - cancel_text.get_width() // 2, 
                                        cancel_button.centery - cancel_text.get_height() // 2))
            
            pygame.display.flip()
            self.clock.tick(60)
        
        # Reset context menu after shape selection
        self.context_menu_active = False

    def delete_node(self, node):
        """Delete the node"""
        if node in self.objects:
            self.objects.remove(node)
        self.context_menu_active = False

    def clear_connections(self, node):
        """Clear all connections from this node"""
        node.connections.clear()
        self.context_menu_active = False

    def setup_tuio_server(self, port):
        """Setup TUIO OSC server"""
        self.dispatcher = dispatcher.Dispatcher()
        self.dispatcher.map("/tuio/2Dcur", self.tuio_callback)

        self.server = ThreadingOSCUDPServer(("127.0.0.1", port), self.dispatcher)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        print(f"TUIO server listening on port {port}")

    def check_two_finger_tap(self):
        """Check if a three-finger tap has occurred"""
        if len(self.active_cursors) != 3:  # Changed from 2 to 3
            return False
            
        # Get the three active cursors
        cursors = [self.cursors[sid] for sid in self.active_cursors if sid in self.cursors]
        if len(cursors) != 3:  # Changed from 2 to 3
            return False
            
        # Calculate center point of the three touch points
        center_x = sum(cursor.x for cursor in cursors) / 3  # Changed from 2 to 3
        center_y = sum(cursor.y for cursor in cursors) / 3  # Changed from 2 to 3
        
        # Calculate maximum distance between any cursor and center
        max_distance = max(
            math.sqrt((cursor.x - center_x)**2 + (cursor.y - center_y)**2)
            for cursor in cursors
        )
        
        # If all three points are close together, it's a three-finger tap
        if max_distance < 120:  # Slightly larger threshold for three fingers
            # Check if it's on an object
            for obj in self.objects:
                if obj.contains_point(center_x, center_y):
                    self.context_menu_active = True
                    self.context_menu_position = (center_x, center_y)
                    self.context_menu_target = obj
                    return True
                    
        return False
            



    def draw_context_menu(self):
        """Draw the context menu for selected node"""
        if not self.context_menu_active or self.context_menu_target is None:
            return
            
        # Define menu options
        menu_options = [
            {"text": "Change Color", "action": lambda: self.cycle_node_color(self.context_menu_target)},
            {"text": "Change Shape", "action": lambda: self.cycle_node_shape(self.context_menu_target)},
            {"text": "Clear Connections", "action": lambda: self.clear_connections(self.context_menu_target)},
            {"text": "Delete Node", "action": lambda: self.delete_node(self.context_menu_target)}
        ]
        
        # Menu dimensions
        menu_width = 200
        menu_height = len(menu_options) * 40
        menu_x = self.context_menu_position[0]
        menu_y = self.context_menu_position[1]
        
        # Keep menu on screen
        if menu_x + menu_width > self.width:
            menu_x = self.width - menu_width
        if menu_y + menu_height > self.height:
            menu_y = self.height - menu_height
        
        # Draw menu background
        menu_rect = pygame.Rect(menu_x, menu_y, menu_width, menu_height)
        pygame.draw.rect(self.screen, (50, 50, 50), menu_rect)
        pygame.draw.rect(self.screen, (200, 200, 200), menu_rect, 2)
        
        # Store option rects for click detection
        self.menu_option_rects = []
        
        # Draw menu options
        for i, option in enumerate(menu_options):
            option_rect = pygame.Rect(menu_x, menu_y + i * 40, menu_width, 40)
            self.menu_option_rects.append((option_rect, option["action"]))
            
            # Highlight on hover
            mouse_pos = pygame.mouse.get_pos()
            if option_rect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, (70, 70, 70), option_rect)
            
            # Draw option text
            text = self.font.render(option["text"], True, (255, 255, 255))
            text_rect = text.get_rect(midleft=(menu_x + 10, menu_y + i * 40 + 20))
            self.screen.blit(text, text_rect)

    # Implementation of context menu actions
    def edit_node_text(self, node):
        """Open a text input for the node"""
        # This would ideally use a proper text input library
        # For simplicity, we'll just set some sample text
        node.text = "Sample Text"  # In a real app, this would open a text input dialog
        self.context_menu_active = False

    def cycle_node_color(self, node):
        """Change the node color"""
        colors = list(self.theme.node_colors.values())
        if node.color in colors:
            idx = colors.index(node.color)
            node.color = colors[(idx + 1) % len(colors)]
        else:
            node.color = colors[0]
        self.context_menu_active = False

    def cycle_node_shape(self, node):
        """Change the node shape"""
        shapes = ["circle", "triangle", "square", "rectangle", "pentagon", "hexagon", "star"]
        if node.shape_type in shapes:
            idx = shapes.index(node.shape_type)
            node.shape_type = shapes[(idx + 1) % len(shapes)]
            node.generate_shape_points()
        else:
            node.shape_type = "circle"
            node.generate_shape_points()
        self.context_menu_active = False

    def delete_node(self, node):
        """Delete the node"""
        if node in self.objects:
            self.objects.remove(node)
        self.context_menu_active = False

    def clear_connections(self, node):
        """Clear all connections from this node"""
        node.connections.clear()
        self.context_menu_active = False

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
        if hasattr(self, 'objects') and self.objects:
            self.record_state()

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
        self.record_state()
        if shape_name in ["triangle", "square", "rectangle", "pentagon", "hexagon", "circle", "star", "arrow"]:
            # Create new object with recognized shape
            new_obj = MindMapNode(x, y, 50, shape_type=shape_name)
            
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
        new_obj = MindMapNode(x, y, 50, shape_type="circle")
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
        
        for cursor in active_cursor_list:
            # Only check stationary cursors
            if abs(cursor.x_vel) < 0.05 and abs(cursor.y_vel) < 0.05:
                # Check if cursor has been down long enough
                if cursor.session_id not in self.selected_objects:
                    press_duration = time.time() - cursor.start_time
                    if press_duration > self.long_press_threshold and not self.connection_in_progress:
                        # Find if cursor is over a node
                        for obj in self.objects:
                            if obj.contains_point(cursor.x, cursor.y):
                                self.connection_source = obj
                                self.connection_start_time = time.time()
                                self.connection_in_progress = True
                                print(f"Connection started from node {obj.node_id}")
                                break
                elif self.connection_in_progress and self.connection_source:
                    # Connection is being dragged
                    target_obj = None
                    for obj in self.objects:
                        if obj.contains_point(cursor.x, cursor.y) and obj != self.connection_source:
                            target_obj = obj
                            break
                    
                    # If released over another node, create connection
                    if cursor.session_id in self.selected_objects and target_obj:
                        self.connection_source.connect_to(target_obj, self.connection_style)
                        print(f"Connection created from {self.connection_source.node_id} to {target_obj.node_id}")
                        self.connection_in_progress = False
                        self.connection_source = None
    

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
            f"• Connection mode: {'ACTIVE' if self.connection_mode_active else 'INACTIVE'}",
            f"Active touches: {len(self.active_cursors)}",
            f"Objects: {len(self.objects)}"
        ]

        y_offset = 10
        for instruction in instructions:
            text = self.font.render(instruction, True, (255, 255, 255))
            self.screen.blit(text, (10, y_offset))
            y_offset += 30

        if hasattr(self, 'buttons'):
            for button in self.buttons:
                button.draw(self.screen, self.font)
            
        # Display recognized shape
        if self.recognized_shape and time.time() - self.recognition_time < self.shape_display_timeout:
            text = self.font.render(f"Recognized: {self.recognized_shape}", True, (255, 255, 0))
            self.screen.blit(text, (self.width - 350, 10))
            
        # Display edit mode status more prominently
        if self.edit_mode:
            mode_text = self.font.render("EDIT MODE ACTIVE", True, (0, 255, 0))
            self.screen.blit(mode_text, (self.width - 350, 50))

    def start_mapping(self):
        """Called when the Start Mapping button is clicked"""
        self.show_welcome = False
        self.mapping_started = True
        print("Mind mapping started!")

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

        if self.connection_in_progress and self.connection_source:
            for cursor in self.cursors.values():
                # Draw from source node to current cursor position
                pygame.draw.line(
                    self.screen,
                    (200, 200, 200),
                    (int(self.connection_source.x), int(self.connection_source.y)),
                    (int(cursor.x), int(cursor.y)),
                    2
                )
                
                # Draw arrow indicating direction
                mid_x = (self.connection_source.x + cursor.x) / 2
                mid_y = (self.connection_source.y + cursor.y) / 2
                
                dx = cursor.x - self.connection_source.x
                dy = cursor.y - self.connection_source.y
                angle = math.atan2(dy, dx)
                
                arrow_size = 10
                pygame.draw.polygon(self.screen, (200, 200, 200), [
                    (mid_x, mid_y),
                    (mid_x - arrow_size * math.cos(angle - 0.5), 
                    mid_y - arrow_size * math.sin(angle - 0.5)),
                    (mid_x - arrow_size * math.cos(angle + 0.5), 
                    mid_y - arrow_size * math.sin(angle + 0.5))
                ])

    def draw_grid(self):
        """Draw a grid pattern on the background"""
        grid_size = 40
        for x in range(0, self.width, grid_size):
            pygame.draw.line(
                self.screen, 
                (50, 60, 70), 
                (x, 0), 
                (x, self.height), 
                1
            )
        for y in range(0, self.height, grid_size):
            pygame.draw.line(
                self.screen, 
                (50, 60, 70), 
                (0, y), 
                (self.width, y), 
                1
            )

    def save_mind_map(self):
        """Save the current mind map to a file"""   
        try:
            # Create a data structure for the mind map
            mind_map_data = {
                "nodes": [],
                "connections": []
            }
            
            # Save nodes
            for obj in self.objects:
                if isinstance(obj, MindMapNode):
                    node_data = {
                        "id": obj.node_id,
                        "x": obj.x,
                        "y": obj.y,
                        "size": obj.size,
                        "shape": obj.shape_type,
                        "color": obj.color,
                        "text": obj.text,
                        "rotation": obj.rotation
                    }
                    mind_map_data["nodes"].append(node_data)
                    
                    # Save connections
                    for connected_node, style in obj.connections:
                        if connected_node in self.objects:
                            connection = {
                                "source": obj.node_id,
                                "target": connected_node.node_id,
                                "style": style
                            }
                            mind_map_data["connections"].append(connection)
            
            # Save to file
            filename = f"mindmap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(filename, "w") as f:
                json.dump(mind_map_data, f, indent=2)
                
            print(f"Mind map saved to {filename}")
            
        except Exception as e:
            print(f"Error saving mind map: {e}")

    def load_mind_map(self):
        """Load a mind map from a file"""
        try:
            # For demo purposes, load the last saved mind map
            files = [f for f in os.listdir('.') if f.startswith('mindmap_') and f.endswith('.json')]
            if not files:
                print("No mind map files found")
                return
                
            filename = max(files)  # Get the most recent file
            
            with open(filename, "r") as f:
                mind_map_data = json.load(f)
                
            # Clear current objects
            self.objects.clear()
            
            # Create nodes
            node_map = {}  # Map node IDs to objects
            for node_data in mind_map_data["nodes"]:
                node = MindMapNode(
                    node_data["x"],
                    node_data["y"],
                    node_data["size"],
                    node_data["shape"],
                    node_data["text"]
                )
                node.node_id = node_data["id"]
                node.color = tuple(node_data["color"])
                node.rotation = node_data["rotation"]
                
                self.objects.append(node)
                node_map[node.node_id] = node
                
            # Create connections
            for conn in mind_map_data["connections"]:
                if conn["source"] in node_map and conn["target"] in node_map:
                    source = node_map[conn["source"]]
                    target = node_map[conn["target"]]
                    source.connect_to(target, conn["style"])
                    
            print(f"Mind map loaded from {filename}")
            
        except Exception as e:
            print(f"Error loading mind map: {e}")

    # Update the run method to include new UI elements and functions
    def run(self):
        """Main application loop"""
        print("Enhanced Multi-Touch Client started!")
        print("Press 'E' to enable edit mode, 'Q' to disable edit mode")
        print("Press 'S' to save, 'L' to load, 'G' to toggle grid")
        
        # Setup UI components
        self.setup_ui()
        
        while self.running:
            # Handle pygame events
            self.check_for_long_press()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                    elif event.key == pygame.K_c:
                        self.record_state()  # Record before clearing
                        self.objects.clear()
                        print("All objects cleared")
                    elif event.key == pygame.K_e:
                        self.edit_mode = True
                        print("Edit mode activated: Shape creation and deletion enabled")
                    elif event.key == pygame.K_q:
                        self.edit_mode = False
                        print("Edit mode deactivated")
                    elif event.key == pygame.K_s:
                        self.save_project()
                        self.save_mind_map()
                    elif event.key == pygame.K_l:
                        self.show_load_dialog()
                        self.load_mind_map()
                    elif event.key == pygame.K_g:
                        self.toggle_grid()
                    elif event.key == pygame.K_RETURN:
                    # Start the application from welcome screen
                        if self.show_welcome:
                            self.show_welcome = False
                    elif event.key == pygame.K_z and pygame.key.get_mods() & pygame.KMOD_CTRL:
                        self.undo()
                    elif event.key == pygame.K_y and pygame.key.get_mods() & pygame.KMOD_CTRL:
                        self.redo()
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left click
                        mouse_pos = pygame.mouse.get_pos()
                        if hasattr(self, 'buttons'):
                            # Update all button hover states
                            for button in self.buttons:
                                button.check_hover(mouse_pos)
                            
                            # Only handle click for the first button that's hovered
                            button_clicked = False
                            for button in self.buttons:
                                if button.hover and not button_clicked:
                                    if button.handle_click():
                                        button_clicked = True
                                        break  # Exit after handling one button
                                
                    if self.context_menu_active and hasattr(self, 'menu_option_rects'):
                        menu_clicked = False
                        for option_rect, action in self.menu_option_rects:
                            if option_rect.collidepoint(mouse_pos):
                                print(f"Menu option clicked: {option_rect}")
                                action()  # Call the associated action
                                menu_clicked = True
                                self.context_menu_active = False  # Close menu after selection
                                break
                                
                        if menu_clicked:
                            continue  # Skip other click handling
                            
                    # Check if click is outside context menu to close it
                    if self.context_menu_active:
                        menu_rect = pygame.Rect(
                            self.context_menu_position[0],
                            self.context_menu_position[1],
                            200,  # menu width
                            len(self.menu_option_rects) * 40  # menu height
                        )
                        if not menu_rect.collidepoint(mouse_pos):
                            self.context_menu_active = False
                elif event.type == pygame.MOUSEMOTION:
                    # Update button hover states
                   if hasattr(self, 'buttons'):
                        for button in self.buttons:
                            button.check_hover(event.pos)

            if self.show_welcome:
                self.theme.draw_welcome_screen(self.screen, self.start_mapping)  # Pass the callback
                pygame.display.flip()
                self.clock.tick(60)
                continue
            # Check for multi-touch gestures
            self.check_three_finger_swipe()
            if self.check_two_finger_tap():
                print("thee-finger tap detected - showing context menu")
            
            self.update_continuous_gestures()
            # Update continuous gestures
            

            # Clear screen
            self.screen.fill(self.theme.background)

            for obj in self.objects:
                obj.draw(self.screen)

            # Draw grid if enabled
            self.draw_grid()
                
            # Draw objects (sorted by z-index)
            for obj in sorted(self.objects, key=lambda x: getattr(x, 'z_index', 0)):
                obj.draw(self.screen)

            # Draw touch cursors and paths
            self.draw_cursors()

            if self.context_menu_active:
                self.draw_context_menu()

            # Draw UI
            self.draw_ui()
            
            # Draw buttons
            # for button in self.buttons:
            #     button.draw(self.screen, self.font)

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