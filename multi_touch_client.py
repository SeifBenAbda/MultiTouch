# filepath: d:\University\SS_25\Multi-touch\Praktikum\mutiltouch\multitouch_app.py
import sys
import pygame
import threading
from tuio_client import TuioClient, TuioListener, TuioCursor
from gesture_recognizer import GestureRecognizer

class Rectangle:
    def __init__(self, x, y, width, height, color=(255, 0, 0)):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.color = color
        self.rotation = 0
        self.scale = 1.0
        
    def contains(self, point_x, point_y):
        return (self.x <= point_x <= self.x + self.width and
                self.y <= point_y <= self.y + self.height)
                
    def draw(self, surface):
        rect = pygame.Rect(self.x, self.y, self.width * self.scale, self.height * self.scale)
        if self.rotation == 0:
            pygame.draw.rect(surface, self.color, rect)
        else:
            # For rotation, we need to create a surface with the rectangle,
            # rotate it, and then blit it onto the main surface
            rect_surface = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            pygame.draw.rect(rect_surface, self.color, rect_surface.get_rect())
            rotated_surface = pygame.transform.rotate(rect_surface, self.rotation * 180 / 3.14159)
            surface.blit(rotated_surface, rotated_surface.get_rect(center=rect.center))


class MultiTouchApp(TuioListener):
    def __init__(self, width=800, height=600):
        self.width = width
        self.height = height
        self.running = False
        self.objects = []
        self.active_cursors = {}
        self.selected_object = None
        self.gesture_recognizer = GestureRecognizer()
        
        # Initialize pygame
        pygame.init()
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("Multi-Touch Application")
        
        # Create some sample objects
        self.objects.append(Rectangle(100, 100, 200, 150, (255, 0, 0)))
        self.objects.append(Rectangle(400, 200, 150, 150, (0, 255, 0)))
        self.objects.append(Rectangle(200, 350, 300, 100, (0, 0, 255)))
        
        # For mouse input
        self.use_mouse = True  # Enable mouse input for testing
        self.mouse_cursor_id = 9999  # Special ID for mouse cursor
        self.mouse_pressed = False
        
    def run(self):
        self.running = True
        clock = pygame.time.Clock()
        
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                
                # Handle mouse events if mouse input is enabled
                if self.use_mouse:
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        # Convert mouse position to normalized coordinates (0-1)
                        x, y = event.pos[0] / self.width, event.pos[1] / self.height
                        # Create a mock TUIO cursor
                        mock_cursor = MockTuioCursor(self.mouse_cursor_id, 0, x, y)
                        self.addTuioCursor(mock_cursor)
                        self.mouse_pressed = True
                    
                    elif event.type == pygame.MOUSEMOTION and self.mouse_pressed:
                        x, y = event.pos[0] / self.width, event.pos[1] / self.height
                        mock_cursor = MockTuioCursor(self.mouse_cursor_id, 0, x, y)
                        self.updateTuioCursor(mock_cursor)
                    
                    elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                        if self.mouse_pressed:
                            x, y = event.pos[0] / self.width, event.pos[1] / self.height
                            mock_cursor = MockTuioCursor(self.mouse_cursor_id, 0, x, y)
                            self.removeTuioCursor(mock_cursor)
                            self.mouse_pressed = False
            
            # Clear the screen
            self.screen.fill((0, 0, 0))
            
            # Draw objects
            for obj in self.objects:
                obj.draw(self.screen)
                
            # Draw touch points
            for cursor_id, cursor in self.active_cursors.items():
                x, y = cursor['x'] * self.width, cursor['y'] * self.height
                pygame.draw.circle(self.screen, (255, 255, 255), (int(x), int(y)), 10)
                
            pygame.display.flip()
            clock.tick(60)
            
        pygame.quit()
        
    def addTuioCursor(self, tcur):
        cursor_id = tcur.getSessionID()
        x, y = tcur.getX(), tcur.getY()
        self.active_cursors[cursor_id] = {'x': x, 'y': y}
        self.gesture_recognizer.add_cursor(cursor_id, x, y)
        
        # Check if the cursor is on an object
        screen_x, screen_y = x * self.width, y * self.height
        for obj in self.objects:
            if obj.contains(screen_x, screen_y):
                self.selected_object = obj
                break
        
    def updateTuioCursor(self, tcur):
        cursor_id = tcur.getSessionID()
        x, y = tcur.getX(), tcur.getY()
        
        if cursor_id in self.active_cursors:
            old_x, old_y = self.active_cursors[cursor_id]['x'], self.active_cursors[cursor_id]['y']
            self.active_cursors[cursor_id] = {'x': x, 'y': y}
            self.gesture_recognizer.update_cursor(cursor_id, x, y)
            
            # Handle object movement if selected
            if self.selected_object:
                # Move the object
                dx = (x - old_x) * self.width
                dy = (y - old_y) * self.height
                self.selected_object.x += dx
                self.selected_object.y += dy
                
            # Handle gestures
            is_pinch, scale_factor = self.gesture_recognizer.detect_pinch()
            if is_pinch and self.selected_object:
                self.selected_object.scale *= scale_factor
                
            is_rotation, rotation_angle = self.gesture_recognizer.detect_rotation()
            if is_rotation and self.selected_object:
                self.selected_object.rotation += rotation_angle
                
            is_swipe, direction = self.gesture_recognizer.detect_swipe(cursor_id)
            if is_swipe:
                print(f"Swipe detected: {direction}")
        
    def removeTuioCursor(self, tcur):
        cursor_id = tcur.getSessionID()
        if cursor_id in self.active_cursors:
            del self.active_cursors[cursor_id]
            self.gesture_recognizer.remove_cursor(cursor_id)
            
        # If no more cursors, deselect object
        if len(self.active_cursors) == 0:
            self.selected_object = None


# Mock TUIO cursor for mouse input
class MockTuioCursor:
    def __init__(self, session_id, cursor_id, x, y):
        self.session_id = session_id
        self.cursor_id = cursor_id
        self.x = x
        self.y = y
    
    def getSessionID(self):
        return self.session_id
    
    def getCursorID(self):
        return self.cursor_id
    
    def getX(self):
        return self.x
    
    def getY(self):
        return self.y

def main():
    app = MultiTouchApp()
    
    # Create and start TUIO client only if mouse input is not the only option
    if not app.use_mouse:
        client = TuioClient(3333)
        client.addTuioListener(app)
        
        # Start TUIO client in a separate thread
        client_thread = threading.Thread(target=client.connect)
        client_thread.daemon = True
        client_thread.start()
    
    # Start the application
    app.run()
    
    # Clean up
    if not app.use_mouse:
        client.disconnect()

if __name__ == "__main__":
    main()