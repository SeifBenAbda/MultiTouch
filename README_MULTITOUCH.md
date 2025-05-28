# filepath: d:\University\SS_25\Multi-touch\Praktikum\mutiltouch\requirements.txt
pygame>=2.0.0
python-osc>=1.8.0
```

## How to run the application:

1. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Run your tracker from the previous lab assignment or use a TUIO simulator

3. Start the multitouch application:
   ```
   python multitouch_app.py
   ```

This implementation fulfills the requirements from the PDF:
- Creates a multitouch client that uses the TUIO protocol
- Provides a graphical interface
- Implements the required TUIO event handlers (add, update, remove)
- Includes gesture recognition for both continuous gestures (pinch, rotation) and discrete gestures (swipe)