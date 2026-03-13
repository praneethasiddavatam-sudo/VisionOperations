"""
╔══════════════════════════════════════════════════════════════════╗
║             🖐  AI VIRTUAL MOUSE — Full Gesture Control  🖐     ║
║                                                                  ║
║  Control your entire laptop with just hand gestures!             ║
║  No mouse needed. Uses MediaPipe + OpenCV + PyAutoGUI.           ║
╚══════════════════════════════════════════════════════════════════╝

GESTURE MAP:
  ☝️  Index finger only         →  MOVE cursor
  ✌️  Index + Middle (pinch)    →  LEFT CLICK
  🤟  Index + Middle + Ring     →  RIGHT CLICK  (pinch index+middle)
  ✋  All 5 fingers open        →  SCROLL  (move hand up/down)
  👍  Thumb + Index only        →  DRAG & DROP  (pinch to grab, release to drop)

KEYBOARD:
  q  →  Quit
"""

import cv2
import numpy as np
import HandTrackingModule as htm
import pyautogui
import time
import math

# ─── CONFIGURATION ───────────────────────────────────────────────
CAM_W, CAM_H    = 640, 480       # Webcam resolution
FRAME_R          = 100            # Frame reduction (border margin)
SMOOTHENING      = 6              # Cursor smoothing factor (higher = smoother)
CLICK_THRESH     = 40             # Pixel distance for pinch detection
SCROLL_SPEED     = 15             # Scroll sensitivity
CLICK_COOLDOWN   = 0.4            # Seconds between clicks to prevent doubles
DRAG_THRESH      = 45             # Pinch threshold for drag start/stop
# ─────────────────────────────────────────────────────────────────

# Disable PyAutoGUI fail-safe (moving mouse to corner won't crash)
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0  # No delay between pyautogui calls

def main():
    # ── Camera Setup ──
    cap = cv2.VideoCapture(0)
    cap.set(3, CAM_W)
    cap.set(4, CAM_H)

    # ── Hand Detector ──
    detector = htm.handDetector(maxHands=1, detectionCon=0.75, trackCon=0.7)

    # ── Screen Size ──
    wScr, hScr = pyautogui.size()

    # ── State Variables ──
    plocX, plocY = 0, 0          # Previous cursor location (for smoothing)
    pTime = 0                     # For FPS calculation
    last_click_time = 0           # Debounce timer
    last_rclick_time = 0          # Right-click debounce
    prev_scroll_y = 0             # Previous hand Y for scroll delta
    is_scrolling = False          # Scroll state tracker
    is_dragging = False           # Drag state tracker
    mode = "IDLE"                 # Current mode for HUD display

    print("╔══════════════════════════════════════════╗")
    print("║   🖐  AI Virtual Mouse is RUNNING  🖐    ║")
    print("╠══════════════════════════════════════════╣")
    print("║  ☝️  Index only       → Move cursor      ║")
    print("║  ✌️  Index+Middle     → Left click       ║")
    print("║  🤟 Index+Mid+Ring   → Right click      ║")
    print("║  ✋  All 5 fingers    → Scroll up/down   ║")
    print("║  👍  Thumb+Index     → Drag & Drop      ║")
    print("║  Press 'q' to quit                       ║")
    print("╚══════════════════════════════════════════╝")
    print("\n⚠️  macOS: Grant Accessibility permission if prompted!")

    while True:
        success, img = cap.read()
        if not success:
            break

        # Mirror the image
        img = cv2.flip(img, 1)

        # 1. Detect Hand
        img = detector.findHands(img)
        lmList, bbox = detector.findPosition(img, draw=False)

        if len(lmList) != 0:
            # 2. Get fingertip coordinates
            x1, y1 = lmList[8][1:]    # Index finger tip
            x2, y2 = lmList[12][1:]   # Middle finger tip

            # 3. Check which fingers are up
            fingers = detector.fingersUp()
            # fingers = [thumb, index, middle, ring, pinky]

            # Draw the active zone rectangle
            cv2.rectangle(img, (FRAME_R, FRAME_R), (CAM_W - FRAME_R, CAM_H - FRAME_R),
                          (255, 0, 255), 2)

            current_time = time.time()

            # ════════════════════════════════════════════
            # MODE 1: MOVE CURSOR — Only Index Finger Up
            # ════════════════════════════════════════════
            if fingers[1] == 1 and fingers[2] == 0 and fingers[0] == 0:
                mode = "MOVE"

                # End drag if it was active
                if is_dragging:
                    pyautogui.mouseUp()
                    is_dragging = False

                # Convert webcam coordinates to screen coordinates
                x3 = np.interp(x1, (FRAME_R, CAM_W - FRAME_R), (0, wScr))
                y3 = np.interp(y1, (FRAME_R, CAM_H - FRAME_R), (0, hScr))

                # Smooth the cursor movement
                clocX = plocX + (x3 - plocX) / SMOOTHENING
                clocY = plocY + (y3 - plocY) / SMOOTHENING

                # Move the actual mouse cursor
                pyautogui.moveTo(int(clocX), int(clocY))
                cv2.circle(img, (x1, y1), 15, (255, 0, 255), cv2.FILLED)
                plocX, plocY = clocX, clocY
                is_scrolling = False

            # ════════════════════════════════════════════
            # MODE 2: LEFT CLICK — Index + Middle Up
            # ════════════════════════════════════════════
            elif fingers[1] == 1 and fingers[2] == 1 and fingers[3] == 0 and fingers[0] == 0:
                mode = "LEFT CLICK"

                # End drag if it was active
                if is_dragging:
                    pyautogui.mouseUp()
                    is_dragging = False

                # Get distance between index and middle finger
                length, img, lineInfo = detector.findDistance(8, 12, img)

                # If fingers are pinched together → Click!
                if length < CLICK_THRESH:
                    if current_time - last_click_time > CLICK_COOLDOWN:
                        cv2.circle(img, (lineInfo[4], lineInfo[5]),
                                   15, (0, 255, 0), cv2.FILLED)
                        pyautogui.click()
                        last_click_time = current_time
                        mode = "CLICKED!"

                is_scrolling = False

            # ════════════════════════════════════════════
            # MODE 3: RIGHT CLICK — Index + Middle + Ring Up
            # ════════════════════════════════════════════
            elif fingers[1] == 1 and fingers[2] == 1 and fingers[3] == 1 and fingers[4] == 0:
                mode = "RIGHT CLICK"

                # End drag if it was active
                if is_dragging:
                    pyautogui.mouseUp()
                    is_dragging = False

                # Get distance between index and middle finger
                length, img, lineInfo = detector.findDistance(8, 12, img)

                # If fingers are pinched together → Right Click!
                if length < CLICK_THRESH:
                    if current_time - last_rclick_time > CLICK_COOLDOWN:
                        cv2.circle(img, (lineInfo[4], lineInfo[5]),
                                   15, (0, 0, 255), cv2.FILLED)
                        pyautogui.rightClick()
                        last_rclick_time = current_time
                        mode = "R-CLICKED!"

                is_scrolling = False

            # ════════════════════════════════════════════
            # MODE 4: SCROLL — All 5 Fingers Open
            # ════════════════════════════════════════════
            elif fingers == [1, 1, 1, 1, 1]:
                mode = "SCROLL"

                # End drag if it was active
                if is_dragging:
                    pyautogui.mouseUp()
                    is_dragging = False

                # Use wrist (landmark 0) Y position for scroll direction
                wrist_y = lmList[0][2]

                if not is_scrolling:
                    prev_scroll_y = wrist_y
                    is_scrolling = True
                else:
                    delta_y = prev_scroll_y - wrist_y
                    if abs(delta_y) > 5:  # Minimum movement threshold
                        scroll_amount = int(delta_y / 5) * SCROLL_SPEED
                        pyautogui.scroll(scroll_amount)
                        prev_scroll_y = wrist_y

            # ════════════════════════════════════════════
            # MODE 5: DRAG — Thumb + Index Finger Only
            # ════════════════════════════════════════════
            elif fingers[0] == 1 and fingers[1] == 1 and fingers[2] == 0 and fingers[3] == 0:
                mode = "DRAG"
                is_scrolling = False

                # Get distance between thumb and index
                length_drag, img, lineInfo_drag = detector.findDistance(4, 8, img)

                # Convert index finger position to screen coords
                x3 = np.interp(x1, (FRAME_R, CAM_W - FRAME_R), (0, wScr))
                y3 = np.interp(y1, (FRAME_R, CAM_H - FRAME_R), (0, hScr))
                clocX = plocX + (x3 - plocX) / SMOOTHENING
                clocY = plocY + (y3 - plocY) / SMOOTHENING

                if length_drag < DRAG_THRESH:
                    # Pinch = Start dragging / Continue dragging
                    if not is_dragging:
                        pyautogui.mouseDown()
                        is_dragging = True
                        mode = "DRAGGING"

                    pyautogui.moveTo(int(clocX), int(clocY))
                    cv2.circle(img, (x1, y1), 20, (0, 165, 255), cv2.FILLED)
                else:
                    # Released pinch = Drop
                    if is_dragging:
                        pyautogui.mouseUp()
                        is_dragging = False
                        mode = "DROPPED"

                    pyautogui.moveTo(int(clocX), int(clocY))

                plocX, plocY = clocX, clocY

            # ════════════════════════════════════════════
            # IDLE — No recognized gesture
            # ════════════════════════════════════════════
            else:
                if is_dragging:
                    pyautogui.mouseUp()
                    is_dragging = False
                is_scrolling = False
                mode = "IDLE"

        else:
            if is_dragging:
                pyautogui.mouseUp()
                is_dragging = False
            is_scrolling = False
            mode = "NO HAND"

        # ── HUD Overlay ──────────────────────────────
        # Dark bar at top
        cv2.rectangle(img, (0, 0), (CAM_W, 60), (20, 20, 20), cv2.FILLED)

        # FPS
        cTime = time.time()
        fps = 1 / (cTime - pTime) if (cTime - pTime) > 0 else 0
        pTime = cTime
        cv2.putText(img, f"FPS: {int(fps)}", (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        # Current Mode
        mode_color = {
            "MOVE": (255, 0, 255),
            "LEFT CLICK": (0, 255, 255),
            "CLICKED!": (0, 255, 0),
            "RIGHT CLICK": (0, 0, 255),
            "R-CLICKED!": (0, 100, 255),
            "SCROLL": (255, 255, 0),
            "DRAG": (0, 165, 255),
            "DRAGGING": (0, 165, 255),
            "DROPPED": (200, 200, 200),
            "IDLE": (150, 150, 150),
            "NO HAND": (100, 100, 100),
        }
        color = mode_color.get(mode, (255, 255, 255))
        cv2.putText(img, f"Mode: {mode}", (200, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

        # Drag indicator
        if is_dragging:
            cv2.putText(img, "HOLDING", (480, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 165, 255), 2)

        # ── Display ──
        cv2.imshow("AI Virtual Mouse", img)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    # Clean up
    if is_dragging:
        pyautogui.mouseUp()
    cap.release()
    cv2.destroyAllWindows()
    print("\n🖐 AI Virtual Mouse stopped. Your real mouse is back in control!")


if __name__ == "__main__":
    main()
