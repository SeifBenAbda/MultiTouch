
import cv2
import numpy as np
import threading
import time
import argparse
from multiprocessing import Process

# Import your existing classes
from tuio_server import TuioServer
from blob_tracker import BlobTracker
TEMPLATES_IMAGE_PATH = './templates.gif'
class VideoProcessor:
    """Processes video input and tracks blobs"""

    def __init__(self, video_source=0, tuio_server=None):
        self.video_source = video_source
        self.tuio_server = tuio_server
        self.blob_tracker = BlobTracker(max_distance=50)

        # Background subtraction setup
        self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
            detectShadows=True, varThreshold=50, history=500
        )

        # Morphological operations kernels
        self.kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        self.kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

        self.cap = None
        self.frame_count = 0

    def initialize_camera(self):
        """Initialize camera or video file"""
        if isinstance(self.video_source, str):
            self.cap = cv2.VideoCapture(self.video_source)
            print(f"Loading video file: {self.video_source}")
        else:
            self.cap = cv2.VideoCapture(self.video_source)
            print(f"Using camera: {self.video_source}")

        if not self.cap.isOpened():
            print("Error: Could not open video source")
            return False

        # Set camera properties for better tracking
        if isinstance(self.video_source, int):
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 30)

        return True

    def process_frame(self, frame):
        """Process single frame and extract blobs"""
        # Get frame dimensions for TUIO server
        if self.tuio_server and self.frame_count == 0:
            height, width = frame.shape[:2]
            self.tuio_server.set_dimensions(width, height)
            
            # Capture reference frame for background subtraction
            self.reference_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            self.frame_count += 1
            return [], np.zeros_like(self.reference_frame)
        
        # Convert current frame to grayscale
        image_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Background Subtraction (simple difference from reference)
        diff = cv2.absdiff(self.reference_frame, image_gray)
        
        # Highpass filter (using blur and diff)
        blur = cv2.blur(diff, (21, 21))
        diff_2 = cv2.absdiff(diff, blur)
        
        # Threshold
        _, thresh = cv2.threshold(diff_2, 17, 255, cv2.THRESH_BINARY)
        
        # Find contours
        contours, hierarchy = cv2.findContours(thresh, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by area and shape
        valid_contours = []
        if hierarchy is not None:
            valid_contours = [contour for contour in contours
                            if 6 < cv2.contourArea(contour) < 100 and len(contour) >= 5]
        
        # Update blob tracker
        tracked_blobs = self.blob_tracker.update(valid_contours)
        
        # Send TUIO data (always send, even if no blobs)
        if self.tuio_server:
            self.tuio_server.send_tuio_data(self.blob_tracker.prev_frame_blobs)
        
        self.frame_count += 1
        return tracked_blobs, thresh

    def run(self, show_video=True):
        """Main processing loop"""
        if not self.initialize_camera():
            return

        print("Video processor started. Press 'q' to quit, 'r' to reset background")

        try:
            while True:
                ret, frame = self.cap.read()
                if not ret:
                    if isinstance(self.video_source, str):
                        # Loop video file
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    else:
                        print("Failed to read from camera")
                        break

                # Process frame
                tracked_blobs, fg_mask = self.process_frame(frame)

                if show_video:
                    # Draw tracked blobs
                    result_frame = self.blob_tracker.draw_blobs(frame)

                    # Show original and processed frames
                    cv2.imshow('Multi-Touch Tracker', result_frame)
                    cv2.imshow('Foreground Mask', fg_mask)

                    # Handle key presses
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        break
                    elif key == ord('r'):
                        # Reset background model
                        self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
                            detectShadows=True, varThreshold=50, history=500
                        )
                        print("Background model reset")

                # Small delay to control processing rate
                time.sleep(0.033)  # ~30 FPS

        except KeyboardInterrupt:
            print("\nShutting down video processor...")
        finally:
            self.cap.release()
            cv2.destroyAllWindows()

def run_client():
    """Run the multi-touch client in a separate process"""
    from multitouch_client import MultiTouchClient
    client = MultiTouchClient(width=1024, height=768, port=3333)
    client.run()

def main():
    parser = argparse.ArgumentParser(description='Multi-Touch Application - Praktikum 4 & 5')
    parser.add_argument('--video', type=str, help='Video file path (default: camera)')
    parser.add_argument('--camera', type=int, default=0, help='Camera index (default: 0)')
    parser.add_argument('--port', type=int, default=3333, help='TUIO port (default: 3333)')
    parser.add_argument('--no-display', action='store_true', help='Run without video display')
    parser.add_argument('--client-only', action='store_true', help='Run only the client (no tracker)')

    args = parser.parse_args()

    print("="*60)
    print("Multi-Touch Application - Praktikum 4 & 5")
    print("Björn Frömmer - TU Darmstadt")
    print("="*60)

    if args.client_only:
        # Run only the client for testing with external TUIO source
        print("Starting client only mode...")
        run_client()
        return

    # Initialize TUIO server
    tuio_server = TuioServer(ip="127.0.0.1", port=args.port)
    print(f"TUIO server initialized on port {args.port}")

    # Determine video source
    video_source = args.video if args.video else args.camera

    # Start the multi-touch client in a separate process
    print("Starting multi-touch client...")
    client_process = Process(target=run_client)
    client_process.start()

    # Small delay to let client start up
    time.sleep(2)

    # Start video processing
    print("Starting video processor...")
    processor = VideoProcessor(video_source, tuio_server)

    try:
        processor.run(show_video=not args.no_display)
    except KeyboardInterrupt:
        print("\nShutting down application...")
    finally:
        # Clean up
        client_process.terminate()
        client_process.join()
        print("Application shut down complete.")

if __name__ == "__main__":
    main()