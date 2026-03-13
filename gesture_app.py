"""
╔══════════════════════════════════════════════════════╗
║   🖐  Hand Gesture App — Unified Launcher  🖐       ║
╚══════════════════════════════════════════════════════╝

A single script that lets you choose at startup:
  [1]  Distance Math Calculator  — measure & calculate with fingers
  [2]  AI Virtual Mouse          — control your entire Mac with gestures
  [Q]  Quit

Run:
    python gesture_app.py
"""

import cv2
import mediapipe as mp
import numpy as np
import math
import time

# ── macOS Quartz mouse control (no Accessibility needed for movement) ──
import Quartz

def _post(event_type, x, y, button=Quartz.kCGMouseButtonLeft):
    pt = Quartz.CGPoint(x, y)
    ev = Quartz.CGEventCreateMouseEvent(None, event_type, pt, button)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)

def mac_move(x, y):
    _post(Quartz.kCGEventMouseMoved, x, y)

def mac_left_click(x, y):
    _post(Quartz.kCGEventLeftMouseDown,  x, y)
    _post(Quartz.kCGEventLeftMouseUp,    x, y)

def mac_right_click(x, y):
    _post(Quartz.kCGEventRightMouseDown, x, y, Quartz.kCGMouseButtonRight)
    _post(Quartz.kCGEventRightMouseUp,   x, y, Quartz.kCGMouseButtonRight)

def mac_mouse_down(x, y):
    _post(Quartz.kCGEventLeftMouseDown, x, y)

def mac_mouse_up(x, y):
    _post(Quartz.kCGEventLeftMouseUp, x, y)

def mac_drag(x, y):
    _post(Quartz.kCGEventLeftMouseDragged, x, y)

def mac_scroll(dx, dy):
    ev = Quartz.CGEventCreateScrollWheelEvent(
        None, Quartz.kCGScrollEventUnitLine, 2, int(dy), int(dx))
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)

def get_screen_size():
    bounds = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
    return int(bounds.size.width), int(bounds.size.height)

import HandTrackingModule as htm

# ─── Shared settings ─────────────────────────────────────
CAM_W, CAM_H  = 1280, 720
PIXELS_PER_CM = 25.0



# ══════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════

def get_pt(lm, idx, w, h):
    return int(lm[idx].x * w), int(lm[idx].y * h)

def dist(p1, p2):
    return math.hypot(p2[0]-p1[0], p2[1]-p1[1])


# ══════════════════════════════════════════════════════════
#  MODE-SELECTION SCREEN
# ══════════════════════════════════════════════════════════

def mode_selection_screen(cap):
    """Shows a fullscreen menu until user presses 1, 2, or Q."""
    print("\n╔══════════════════════════════════════╗")
    print("║   🖐  Hand Gesture App Launcher      ║")
    print("╠══════════════════════════════════════╣")
    print("║  Press  1  → Math Calculator         ║")
    print("║  Press  2  → AI Virtual Mouse        ║")
    print("║  Press  Q  → Quit                    ║")
    print("╚══════════════════════════════════════╝\n")

    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        frame = cv2.flip(frame, 1)

        # Dark overlay
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (CAM_W, CAM_H), (15, 15, 15), -1)
        cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

        # Title
        cv2.putText(frame, "🖐  Hand Gesture App", (200, 120),
                    cv2.FONT_HERSHEY_DUPLEX, 2.0, (0, 220, 255), 3)
        cv2.putText(frame, "Choose your mode:", (350, 200),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2)

        # Option boxes
        # Box 1 — Math
        cv2.rectangle(frame, (150, 280), (560, 420), (40, 40, 40), -1)
        cv2.rectangle(frame, (150, 280), (560, 420), (0, 220, 255), 3)
        cv2.putText(frame, "Press  1", (220, 340),
                    cv2.FONT_HERSHEY_DUPLEX, 1.4, (0, 220, 255), 3)
        cv2.putText(frame, "Math Calculator", (175, 400),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)

        # Box 2 — Mouse
        cv2.rectangle(frame, (700, 280), (1110, 420), (40, 40, 40), -1)
        cv2.rectangle(frame, (700, 280), (1110, 420), (0, 255, 100), 3)
        cv2.putText(frame, "Press  2", (770, 340),
                    cv2.FONT_HERSHEY_DUPLEX, 1.4, (0, 255, 100), 3)
        cv2.putText(frame, "AI Virtual Mouse", (715, 400),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)

        # Quit hint
        cv2.putText(frame, "Press Q to quit", (520, 520),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (120, 120, 120), 1)

        cv2.imshow("🖐 Hand Gesture App", frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord('1'):
            return 'math'
        elif key == ord('2'):
            return 'mouse'
        elif key in (ord('q'), ord('Q'), 27):
            return 'quit'


# ══════════════════════════════════════════════════════════
#  MODE 1 — DISTANCE MATH CALCULATOR
# ══════════════════════════════════════════════════════════

STATE_NUM1   = 0
STATE_OP     = 1
STATE_NUM2   = 2
STATE_RESULT = 3

STATE_MSG = {
    STATE_NUM1:   "Step 1: Set Thumb↔Finger distance → PINCH (Index+Middle) to save",
    STATE_OP:     "Step 2: Press  +  -  *  /  on keyboard to choose operator",
    STATE_NUM2:   "Step 3: Set new distance → PINCH again to calculate",
    STATE_RESULT: "Result shown! Press C to clear or M to go back to menu.",
}

def run_math_calculator(cap):
    mp_hands = mp.solutions.hands
    hd = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.75, min_tracking_confidence=0.6)
    mp_draw = mp.solutions.drawing_utils

    state = STATE_NUM1
    num1 = num2 = result = op = None
    delay = 0
    target_idx  = 8    # Index fingertip (default)
    target_name = "Index"

    print("\n[MATH CALCULATOR] Running. Press M to go back to menu, Q to quit.")

    while True:
        ok, img = cap.read()
        if not ok: break
        img = cv2.flip(img, 1)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = hd.process(rgb)

        h, w = img.shape[:2]
        cm_dist = 0.0

        if results.multi_hand_landmarks:
            for lm in results.multi_hand_landmarks:
                mp_draw.draw_landmarks(img, lm, mp_hands.HAND_CONNECTIONS)

                # Measurement: Thumb (4) → chosen finger
                tx, ty = get_pt(lm.landmark, 4, w, h)
                fx, fy = get_pt(lm.landmark, target_idx, w, h)
                cx, cy = (tx+fx)//2, (ty+fy)//2

                cv2.circle(img, (tx, ty), 12, (0, 200, 255), -1)
                cv2.circle(img, (fx, fy), 12, (0, 200, 255), -1)
                cv2.line(img, (tx, ty), (fx, fy), (0, 200, 255), 3)

                pix = dist((tx,ty),(fx,fy))
                cm_dist = 0.0 if pix < 38 else round(pix / PIXELS_PER_CM, 2)
                dot_c = (0,255,0) if pix < 38 else (0,255,255)
                cv2.circle(img, (cx, cy), 14, dot_c, -1)
                cv2.putText(img, f"{cm_dist:.1f} cm",
                            (cx-40, cy-25), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255,255,255), 3)
                cv2.putText(img, f"Thumb→{target_name}",
                            (tx-20, ty-18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0,200,255), 2)

                # Pinch trigger: Index (8) + Middle (12)
                ix, iy = get_pt(lm.landmark, 8, w, h)
                mx2, my2 = get_pt(lm.landmark, 12, w, h)
                trig = dist((ix,iy),(mx2,my2))
                tc = (0,255,0) if trig < 35 else (180,180,180)
                cv2.circle(img, (ix,iy), 8, tc, -1)
                cv2.circle(img, (mx2,my2), 8, tc, -1)

                if trig < 35 and delay == 0:
                    if state == STATE_NUM1:
                        num1 = cm_dist; state = STATE_OP
                        print(f"  Saved Number 1 = {num1:.1f} cm")
                    elif state == STATE_NUM2:
                        num2 = cm_dist
                        if   op=='+': result = num1 + num2
                        elif op=='-': result = num1 - num2
                        elif op=='*': result = num1 * num2
                        elif op=='/': result = num1 / num2 if num2 else 0
                        state = STATE_RESULT
                        print(f"  {num1:.1f} {op} {num2:.1f} = {result:.2f}")
                    delay = 1

        if delay:
            delay += 1
            if delay > 22: delay = 0

        # HUD
        cv2.rectangle(img, (0,0), (w, 210), (20,20,20), -1)

        # Equation line
        eq = ""
        if num1 is not None: eq += f"{num1:.1f} cm"
        if op:               eq += f"  {op}  "
        if num2 is not None: eq += f"{num2:.1f} cm"
        if result is not None: eq += f"  =  {result:.2f} cm"
        cv2.putText(img, STATE_MSG[state], (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0,220,255), 2)
        cv2.putText(img, eq if eq else "---", (20, 115),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255,255,255), 4)
        cv2.putText(img, f"Keys: 1=Index  2=Middle  3=Ring  4=Pinky  |  C=Clear  M=Menu  Q=Quit",
                    (20, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (130,130,130), 1)

        cv2.imshow("🖐 Hand Gesture App", img)
        key = cv2.waitKey(1) & 0xFF

        if key == ord('q'):    return 'quit'
        elif key == ord('m'): return 'menu'
        elif key == ord('c'):
            state, num1, op, num2, result = STATE_NUM1, None, None, None, None
        elif key == ord('1'): target_idx, target_name = 8,  "Index"
        elif key == ord('2'): target_idx, target_name = 12, "Middle"
        elif key == ord('3'): target_idx, target_name = 16, "Ring"
        elif key == ord('4'): target_idx, target_name = 20, "Pinky"
        elif state == STATE_OP:
            if key == ord('+'): op='+'; state=STATE_NUM2
            elif key == ord('-'): op='-'; state=STATE_NUM2
            elif key == ord('*'): op='*'; state=STATE_NUM2
            elif key == ord('/'): op='/'; state=STATE_NUM2

    return 'quit'


# ══════════════════════════════════════════════════════════
#  MODE 2 — AI VIRTUAL MOUSE
# ══════════════════════════════════════════════════════════

def run_virtual_mouse(cap):
    FRAME_R      = 120
    SMOOTH       = 7
    CLICK_THRESH = 38
    SCROLL_SPD   = 3
    COOLDOWN     = 0.4

    detector = htm.handDetector(maxHands=1, detectionCon=0.78, trackCon=0.7)

    # Use native Quartz screen size
    wScr, hScr = get_screen_size()

    plocX = plocY = 0
    pTime = 0
    last_lclick   = 0
    last_rclick   = 0
    prev_wrist_y  = 0
    scroll_active = False
    drag_active   = False
    mode_name     = "IDLE"

    print(f"\n[VIRTUAL MOUSE] Running. Screen: {wScr}x{hScr}")
    print("  ☝️  Index only         → Move cursor")
    print("  ✌️  Index+Middle pinch → Left click")
    print("  🤟  +Ring pinch        → Right click")
    print("  ✋  All 5 open         → Scroll up/down")
    print("  👍  Thumb+Index pinch  → Drag & Drop")
    print("  M → Back to menu  |  Q → Quit\n")

    while True:
        ok, img = cap.read()
        if not ok: break
        img = cv2.flip(img, 1)

        img = detector.findHands(img)
        lmList, _ = detector.findPosition(img, draw=False)
        h, w = img.shape[:2]
        now = time.time()

        if len(lmList) != 0:
            x1, y1 = lmList[8][1:]    # Index tip
            fingers = detector.fingersUp()
            # fingers = [thumb, index, middle, ring, pinky]

            # Active zone rectangle
            cv2.rectangle(img, (FRAME_R, FRAME_R+80),
                          (CAM_W-FRAME_R, CAM_H-FRAME_R),
                          (255, 0, 255), 2)

            def to_screen(px, py):
                sx = np.interp(px, (FRAME_R, CAM_W-FRAME_R), (0, wScr))
                sy = np.interp(py, (FRAME_R+80, CAM_H-FRAME_R), (0, hScr))
                return sx, sy

            # ── MOVE ── Index only
            if fingers[1]==1 and fingers[2]==0 and fingers[0]==0 and fingers[3]==0:
                mode_name = "MOVE"
                if drag_active:
                    mac_mouse_up(int(plocX), int(plocY))
                    drag_active = False
                sx, sy = to_screen(x1, y1)
                clocX = plocX + (sx - plocX) / SMOOTH
                clocY = plocY + (sy - plocY) / SMOOTH
                
                mac_move(int(clocX), int(clocY))
                cv2.circle(img, (x1,y1), 14, (255,0,255), -1)
                plocX, plocY  = clocX, clocY
                scroll_active = False

            # ── LEFT CLICK ── Index + Middle (no ring, no thumb)
            elif fingers[1]==1 and fingers[2]==1 and fingers[3]==0 and fingers[0]==0:
                mode_name = "LEFT CLICK"
                if drag_active:
                    mac_mouse_up(int(plocX), int(plocY))
                    drag_active = False
                length, img, li = detector.findDistance(8, 12, img)
                if length < CLICK_THRESH and (now - last_lclick) > COOLDOWN:
                    cv2.circle(img, (li[4],li[5]), 15, (0,255,0), -1)
                    mac_left_click(int(plocX), int(plocY))
                    last_lclick = now
                    mode_name = "CLICKED!"
                scroll_active = False

            # ── RIGHT CLICK ── Index + Middle + Ring
            elif fingers[1]==1 and fingers[2]==1 and fingers[3]==1 and fingers[4]==0:
                mode_name = "RIGHT CLICK"
                if drag_active:
                    mac_mouse_up(int(plocX), int(plocY))
                    drag_active = False
                length, img, li = detector.findDistance(8, 12, img)
                if length < CLICK_THRESH and (now - last_rclick) > COOLDOWN:
                    cv2.circle(img, (li[4],li[5]), 15, (0,0,255), -1)
                    mac_right_click(int(plocX), int(plocY))
                    last_rclick = now
                    mode_name = "R-CLICKED!"
                scroll_active = False

            # ── SCROLL ── All 5 fingers
            elif fingers == [1,1,1,1,1]:
                mode_name = "SCROLL"
                if drag_active:
                    mac_mouse_up(int(plocX), int(plocY))
                    drag_active = False
                wrist_y = lmList[0][2]
                if not scroll_active:
                    prev_wrist_y = wrist_y
                    scroll_active = True
                else:
                    delta = prev_wrist_y - wrist_y
                    if abs(delta) > 4:
                        mac_scroll(0, int(delta * SCROLL_SPD / 15))
                        prev_wrist_y = wrist_y

            # ── DRAG ── Thumb + Index only
            elif fingers[0]==1 and fingers[1]==1 and fingers[2]==0 and fingers[3]==0:
                mode_name = "DRAG"
                scroll_active = False
                length_d, img, li_d = detector.findDistance(4, 8, img)
                sx, sy = to_screen(x1, y1)
                clocX = plocX + (sx - plocX) / SMOOTH
                clocY = plocY + (sy - plocY) / SMOOTH

                if length_d < 42:
                    if not drag_active:
                        mac_mouse_down(int(clocX), int(clocY))
                        drag_active = True
                        mode_name = "DRAGGING"
                    mac_drag(int(clocX), int(clocY))
                    cv2.circle(img, (x1,y1), 20, (0,165,255), -1)
                else:
                    if drag_active:
                        mac_mouse_up(int(clocX), int(clocY))
                        drag_active = False
                        mode_name = "DROPPED"
                    mac_move(int(clocX), int(clocY))

                plocX, plocY = clocX, clocY

            else:
                if drag_active:
                    mac_mouse_up(int(plocX), int(plocY))
                    drag_active = False
                scroll_active = False
                mode_name = "IDLE"

        else:
            if drag_active:
                mac_mouse_up(int(plocX), int(plocY))
                drag_active = False
            scroll_active = False
            mode_name = "NO HAND"

        # HUD
        cv2.rectangle(img, (0, 0), (CAM_W, 75), (20, 20, 20), -1)
        cTime = time.time()
        fps = 1/(cTime - pTime) if (cTime-pTime) > 0 else 0
        pTime = cTime
        cv2.putText(img, f"FPS:{int(fps)}", (12, 52),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,255,0), 2)
        MODE_COLORS = {
            "MOVE":(255,0,255), "CLICKED!":(0,255,0), "R-CLICKED!":(0,100,255),
            "LEFT CLICK":(0,230,255), "RIGHT CLICK":(0,0,255),
            "SCROLL":(255,255,0), "DRAG":(0,165,255), "DRAGGING":(0,165,255),
            "DROPPED":(180,180,180), "IDLE":(120,120,120), "NO HAND":(80,80,80),
        }
        col = MODE_COLORS.get(mode_name, (255,255,255))
        cv2.putText(img, f"Mode: {mode_name}", (130, 52),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, col, 3)
        gest_hint = "☝Move  ✌LClick  🤟RClick  ✋Scroll  👍Drag  |  M=Menu  Q=Quit"
        cv2.putText(img, gest_hint, (12, 720-12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100,100,100), 1)

        cv2.imshow("🖐 Hand Gesture App", img)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'): return 'quit'
        elif key == ord('m'): return 'menu'

    return 'quit'


# ══════════════════════════════════════════════════════════
#  MAIN LAUNCHER
# ══════════════════════════════════════════════════════════

def main():
    cap = cv2.VideoCapture(0)
    cap.set(3, CAM_W)
    cap.set(4, CAM_H)

    print("\n🖐 Hand Gesture App — Starting up...")
    print("✅ macOS Quartz loaded — native zero-lag mouse control active")
    print("   (Note: If clicks don't register, macOS may still need Accessibility permission)\n")

    while True:
        result = mode_selection_screen(cap)

        if result == 'quit':
            break
        elif result == 'math':
            action = run_math_calculator(cap)
            if action == 'quit':
                break
            # else 'menu' → loop back to selection
        elif result == 'mouse':
            action = run_virtual_mouse(cap)
            if action == 'quit':
                break

    cap.release()
    cv2.destroyAllWindows()
    print("\n✅ Hand Gesture App closed. Goodbye!")


if __name__ == "__main__":
    main()
