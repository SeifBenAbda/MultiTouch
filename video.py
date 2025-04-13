# Multitouch Finger Detection Framework v5.1
# for Python & OpenCV
#
# Bjoern Froemmer, January 2010 - October 2024

import cv2
import time

def run():

    # time
    frame_time_start = 0
    frame_time_ms = 0

    # framecounter
    frame_counter = 0

    # create window and make it full-screen capable, set to 720p default
    cv2.namedWindow("multi-touch", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("multi-touch", 720, 480)

    # loop through the video frames
    while True:

        # start time
        frame_time_start = time.time()

        # if the last frame of the video is reached, reset the frame_counter and start again
        if frame_counter == cap.get(cv2.CAP_PROP_FRAME_COUNT):
            frame_counter = 0
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        success, frame = cap.read()

        if success:

            # make a copy of the original frame
            image = frame.copy()

            #--------------------------
            # your code goes here
            #--------------------------

            # show framecounter and frametime
            cv2.putText(image, "frame #" + str(frame_counter), (0, 15), cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1, cv2.LINE_8)
            cv2.putText(image, "time per frame: " + str(frame_time_ms) + "ms", (0, 30), cv2.FONT_HERSHEY_PLAIN, 1, (255, 255, 255), 1, cv2.LINE_8)

            # display frame
            cv2.imshow("multi-touch", image)

            # need this!
            k = cv2.waitKey(50)
            if k==27: # Esc key to stop
                break

            # count the frame
            frame_counter += 1

            # calculate time in milliseconds
            frame_time_ms = round((time.time() - frame_time_start)*1000)

# open video stream
#cap = cv2.VideoCapture(0, cv2.CAP_DSHOW) # open camera
cap = cv2.VideoCapture("mt_camera_raw.AVI", cv2.CAP_FFMPEG) # open video file (complete PATH might be needed!)
if not cap.isOpened():
    print('Unable to load the video, please check path and filename!')
    quit()

# run main program
run()