# Multitouch Finger Detection Framework with Blob Tracking
# for Python & OpenCV

import cv2
import time
from blob_tracker import BlobTracker
from tuio_server import TuioServer

def run():
    # Initialize blob tracker
    tracker = BlobTracker(max_distance=50)
    
    # Initialize TUIO server
    tuio_server = TuioServer(ip="127.0.0.1", port=3333)
    
    # timing
    frame_time_start = 0
    frame_time_ms = 0
    frame_counter = 0

    # create window
    cv2.namedWindow("multi-touch", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("multi-touch", 720, 480)
    
    # Get frame dimensions for normalization
    height, width = reference.shape
    tuio_server.set_dimensions(width, height)

    while True:
        # timing start
        frame_time_start = time.time()

        # reset frame if at end
        if frame_counter == cap.get(cv2.CAP_PROP_FRAME_COUNT):
            frame_counter = 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        success, frame = cap.read()
        if not success:
            break

        # copy and convert to grayscale
        image = frame.copy()
        image_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Background Subtraction
        diff = cv2.absdiff(reference, image_gray)

        # Highpass filter
        blur = cv2.blur(diff, (21, 21))
        diff_2 = cv2.absdiff(diff, blur)

        # Threshold
        _, thresh = cv2.threshold(diff_2, 17, 255, cv2.THRESH_BINARY)

        # Contour Detection
        contours, hierarchy = cv2.findContours(thresh, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        
        # Update blob tracker with new contours
        if hierarchy is not None:
            valid_contours = [contour for contour in contours 
                              if 6 < cv2.contourArea(contour) < 100 and len(contour) >= 5]
            tracked_blobs = tracker.update(valid_contours)
            image = tracker.draw_blobs(image)
            
            # Send tracked blobs via TUIO
            tuio_server.send_tuio_data(tracker.prev_frame_blobs)

        # Text overlay
        cv2.putText(image, f"frame #{frame_counter}", (10, 15),
                    cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)
        cv2.putText(image, f"time per frame: {frame_time_ms}ms", (10, 30),
                    cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)
        cv2.putText(image, "TUIO server: active", (10, 45),
                    cv2.FONT_HERSHEY_PLAIN, 1, (0, 255, 0), 1)

        # Show results
        cv2.imshow("multi-touch", image)
        # Optionally show threshold debug window
        cv2.imshow("threshold", thresh)

        # Break on ESC
        key = cv2.waitKey(50)
        if key == 27:
            break

        # Update counters
        frame_counter += 1
        frame_time_ms = round((time.time() - frame_time_start) * 1000)

    # Release everything
    cap.release()
    cv2.destroyAllWindows()

# open video stream
cap = cv2.VideoCapture("D://University//SS_25//Multi-touch//Praktikum//mutiltouch//video//mt_camera_raw.AVI", cv2.CAP_FFMPEG)  # adjust path if needed
if not cap.isOpened():
    print('Unable to load the video, please check path and filename!')
    quit()

# Read the first frame to use as background reference
ret, first_frame = cap.read()
if not ret:
    print('Failed to read the first frame!')
    quit()
reference = cv2.cvtColor(first_frame, cv2.COLOR_BGR2GRAY)

# run main
run()