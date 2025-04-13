import cv2
import numpy as np

# Load images
background = cv2.imread('pictures/1.jpg')
hand = cv2.imread('pictures/2.jpg')

bg_gray = cv2.cvtColor(background, cv2.COLOR_BGR2GRAY)
hand_gray = cv2.cvtColor(hand, cv2.COLOR_BGR2GRAY)

#  Background Subtraction
diff = cv2.absdiff(hand_gray, bg_gray)

# simple highpass filter
blur = cv2.blur(diff, (21, 21))
highpass = cv2.absdiff(diff, blur)

#  Thresholding
ret, thresh = cv2.threshold(highpass, 17, 255, cv2.THRESH_BINARY)

# Contour Detection
contours, hierarchy = cv2.findContours(thresh, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)

# --- Step 5: Draw valid blobs ---
result = np.zeros_like(thresh.copy())
font = cv2.FONT_HERSHEY_SIMPLEX
id_counter = 1

if hierarchy is not None:
    for contour in contours:
        area = cv2.contourArea(contour)
        if 6 < area < 100:
            # Draw ellipse
            ellipse = cv2.fitEllipse(contour)
            cv2.ellipse(result, ellipse, (255, 255, 255), 1)

            # Compute center
            M = cv2.moments(contour)
            if M['m00'] != 0:
                cx = int(M['m10'] / M['m00'])
                cy = int(M['m01'] / M['m00'])

                # Draw center crosshair
                cv2.drawMarker(result, (cx, cy), (255, 255, 255), cv2.MARKER_CROSS, 20, 1)

                # Label with ID
                cv2.putText(result, f"{id_counter}", (cx + 10, cy - 10), font, 0.5, (255, 255, 255), 1)
                id_counter += 1

# --- Display ---
cv2.imshow("Original Frame with Blobs", result)
cv2.waitKey(0)
cv2.destroyAllWindows()
