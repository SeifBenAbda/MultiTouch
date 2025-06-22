# Project Overview
The application demonstrates advanced multi-touch interaction techniques and provides a practical tool for creating and organizing ideas visually.

-   Multi-touch tracking using computer vision
-   TUIO protocol for touch communication
-   Gesture recognition using the $1 algorithm
-   Interactive mind mapping with nodes and connections
-   Real-time manipulation of objects (translation, scaling, rotation)

# Requirements & Features

Requirements & Features
Praktikum Requirements Met
4.0 Grade (Minimum Requirements)
✅ Functional Multi-Touch Tracker: Computer vision-based blob tracking with stable ID assignment ✅ Video Processing: Works with provided test videos and live camera input

3.0 Grade Requirements
✅ TUIO Integration: Complete TUIO framework implementation ✅ Client-Server Communication: Stable data transmission to test clients ✅ Compatibility: Works with TUIODemo and TUIODump

2.0 Grade Requirements
✅ Custom Multi-Touch Client: Full-featured client application ✅ Object Manipulation: Translation, scaling, and rotation of objects ✅ Continuous Gestures: Real-time multi-touch gesture processing

1.0-1.7 Grade Requirements
✅ Complex Gesture Recognition: $1 algorithm implementation for discrete gestures ✅ Simple Gestures: Circle and line detection using mathematical algorithms ✅ Comprehensive Application: Mind mapping tool covering all interaction types

Technical Features
- Real-time video processing with background subtraction
- Blob tracking with Hungarian algorithm for ID consistency
- TUIO 2.0 protocol implementation
- $1 Gesture Recognizer for shape detection
- Multi-touch gestures: pinch-to-zoom, rotation, translation
- Mind mapping functionality with node connections
- File I/O operations for saving/loading projects
Customizable UI with themes and controls

# How to Run
The only file you need to care about is multitouch_client.py which contains all the funtional code, other files are imported to the `multitouch_client.py` to help it run.
1. Run the command: This for testing
```
python main_application.py --client-only
```

2. Run the TuioSimulator.jar (download link on moodle): This will help you demonstrate the finger actions:

TUIO_simulator tutorials:

-------
* Dragging objects onto the white table surface will make them visible
  for the "virtual sensor". An activated object is marked with a green frame.
  The corresponding object ID number is written onto the object surface.

* Shift-Dragging an object is equivalent to lifting an object from the surface.

* Right-Dragging an object rotates it.
  The black bar within the object indicates its current rotation angle. 

* Shift-Right-Dragging is changing the face of volumetric objects.
  Volumetric objects (e.g. cubes) are marked with a dot in their centre.

* Simple mouse-dragging on the table creates cursor events

* Press SHIFT while dragging to create a sticky cursor 

* Continue to manipulate any sticky cursor by moving its gray area 

* Remove sticky cursors by SHIFT clicking in its gray area 

* Press CTRL while dragging to add a cursor to a group

* Moving any cursor of a group will move the other group members

* Remove cursors from a group by CTRL clicking in its dark gray area 

* Choosing "Reset" from the "File" menu, resets the Simulator to its original state. 

* Enabling "Verbose" in the "File" menu, will print TUIO events to the console. 


# Testing the Application
1. Start the application:
```
    python main_application.py --client-only

```

2. Gesture Recognition Test
-   Draw shapes using the TUIO Simulator, but you have to follow the $1 Dollar gestures.
-> it will detect the gestures you drew

3. Multi-Touch Gestures Test
- Two-finger pinch: Scale objects
- Two-finger rotation: Rotate objects
- Single finger drag: Move objects
- Three-finger tap: Open context menu

4. Mind Mapping Features Test
- Node Creation
- Connections
- Context Menu

5. Keyboard Controls

- E : Enter edit mode, allow you to create objects that you draw
- Q: Quit the edit mode
- Connection button: allow you to enter MindMap Mode so you can coonect nodes object together exactly like how mindmap works
- ESC: Exit application

# Gesture Recognition
- Triangle - Creates triangle node
- Rectangle - Creates rectangular node
- Circle - Creates circular node
- Star - Creates star-shaped node
- Arrow - Creates directional indicator
- Check - Marks completion
- X - Deletion gesture
- Line - Connects or deletes objects
