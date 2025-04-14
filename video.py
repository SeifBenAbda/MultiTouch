# Multitouch Finger Detection Framework v5.1
# for Python & OpenCV
#
# Bjoern Froemmer, January 2010 - October 2024

import cv2
import time


def run():
    # timing
    frame_time_start = 0
    frame_time_ms = 0
    frame_counter = 0

    # create window
    cv2.namedWindow("multi-touch", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("multi-touch", 720, 480)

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
        if hierarchy is not None:
            for contour in contours:
                area = cv2.contourArea(contour)
                if 6 < area < 100 and len(contour) >= 5:  # fitEllipse needs at least 5 points
                        ellipse = cv2.fitEllipse(contour)
                        cv2.ellipse(image, ellipse, (255, 255, 255), 2)  # Draw on color frame
                        cv2.ellipse(thresh, ellipse, (255, 255, 255), 2)  # Draw on color frame

        # Text overlay
        cv2.putText(image, f"frame #{frame_counter}", (10, 15),
                    cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)
        cv2.putText(image, f"time per frame: {frame_time_ms}ms", (10, 30),
                    cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1)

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
cap = cv2.VideoCapture("video/mt_camera_raw.AVI", cv2.CAP_FFMPEG)  # adjust path if needed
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
