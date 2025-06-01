import numpy as np
import math
from dollar import Dollar, Stroke

class ShapeRecognizer:
    """Enhanced gesture recognition using $1 algorithm for geometric shapes"""
    
    def __init__(self):
        self.dollar = Dollar()  # Use the existing Dollar implementation
        self.add_shape_templates()
        
    def add_shape_templates(self):
        """Add geometric shape templates to the recognizer"""
        # Define points for common geometric shapes
        
        # Triangle template
        triangle_points = []
        for i in range(3):
            angle = (2 * math.pi * i) / 3 - math.pi/2
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            triangle_points.append((x, y))
        # Close the shape
        triangle_points.append(triangle_points[0])
        
        # Square template
        square_points = []
        for i in range(4):
            angle = (2 * math.pi * i) / 4 + math.pi/4
            x = 100 * math.cos(angle) 
            y = 100 * math.sin(angle)
            square_points.append((x, y))
        # Close the shape
        square_points.append(square_points[0])
        
        # Rectangle template
        rect_points = []
        rect_points.append((-150, -75))
        rect_points.append((150, -75))
        rect_points.append((150, 75))
        rect_points.append((-150, 75))
        rect_points.append((-150, -75))  # Close the shape
        
        # Pentagon template
        pentagon_points = []
        for i in range(5):
            angle = (2 * math.pi * i) / 5 - math.pi/2
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            pentagon_points.append((x, y))
        pentagon_points.append(pentagon_points[0])  # Close the shape
        
        # Hexagon template
        hexagon_points = []
        for i in range(6):
            angle = (2 * math.pi * i) / 6
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            hexagon_points.append((x, y))
        hexagon_points.append(hexagon_points[0])  # Close the shape
        
        # Circle template (approximated with many points)
        circle_points = []
        for i in range(32):
            angle = (2 * math.pi * i) / 32
            x = 100 * math.cos(angle)
            y = 100 * math.sin(angle)
            circle_points.append((x, y))
        circle_points.append(circle_points[0])  # Close the shape
        
        # Star template
        star_points = []
        for i in range(5):
            # Outer point
            angle_out = (2 * math.pi * i) / 5 - math.pi/2
            x_out = 100 * math.cos(angle_out)
            y_out = 100 * math.sin(angle_out)
            star_points.append((x_out, y_out))
            
            # Inner point
            angle_in = (2 * math.pi * i) / 5 + math.pi/5 - math.pi/2
            x_in = 40 * math.cos(angle_in)
            y_in = 40 * math.sin(angle_in)
            star_points.append((x_in, y_in))
        star_points.append(star_points[0])  # Close the shape
        
        # Arrow template
        arrow_points = []
        arrow_points.append((0, -100))     # Tip of arrow
        arrow_points.append((-50, 0))      # Left wing
        arrow_points.append((-25, 0))      # Left indent
        arrow_points.append((-25, 100))    # Left base
        arrow_points.append((25, 100))     # Right base
        arrow_points.append((25, 0))       # Right indent
        arrow_points.append((50, 0))       # Right wing
        arrow_points.append((0, -100))     # Back to tip
        
        # Add all templates to the recognizer
        self.add_template("triangle", triangle_points)
        self.add_template("square", square_points)
        self.add_template("rectangle", rect_points)
        self.add_template("pentagon", pentagon_points)
        self.add_template("hexagon", hexagon_points)
        self.add_template("circle", circle_points)
        self.add_template("star", star_points)
        self.add_template("arrow", arrow_points)
    
    def add_template(self, name, points):
        """Add a new template to the recognizer"""
        # Create a stroke and preprocess it
        stroke = Stroke(points)
        # Add to the dollar recognizer templates
        stroke.name = name
        self.dollar.unistrokes.append(stroke)
    
    def recognize(self, points):
        """Recognize a gesture using the $1 algorithm"""
        if len(points) < 10:
            return None, 0.0
        
        # The dollar recognizer expects a list of (x,y) point tuples
        # Convert if necessary
        if isinstance(points, np.ndarray):
            points = [(float(p[0]), float(p[1])) for p in points]
        
        try:
            # Check if the path has enough variation in both dimensions
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            
            x_range = max(xs) - min(xs)
            y_range = max(ys) - min(ys)
            
            # If the path is too flat in either dimension, don't attempt recognition
            if x_range < 10 or y_range < 10:
                print("Path has insufficient variation in one or both dimensions")
                return None, 0.0
                
            # Get recognized gesture name
            gesture_name = self.dollar.get_gesture(points)
            
            # Calculate confidence (could be enhanced)
            # Currently returning a default confidence of 1.0
            confidence = 1.0
            
            return gesture_name, confidence
            
        except ZeroDivisionError:
            print("ZeroDivisionError during gesture recognition - path is too flat")
            return None, 0.0
        except Exception as e:
            print(f"Error during gesture recognition: {str(e)}")
            return None, 0.0