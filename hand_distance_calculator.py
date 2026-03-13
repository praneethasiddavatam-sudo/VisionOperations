import cv2
import mediapipe as mp
import math

# ─── STATES ──────────────────────────────
STATE_WAITING_NUM1   = 0   # Waiting for user to set first number
STATE_WAITING_OP     = 1   # Number 1 saved. Waiting for operator key
STATE_WAITING_NUM2   = 2   # Operator set. Waiting for user to set second number
STATE_SHOW_RESULT    = 3   # Result is displayed
# ─────────────────────────────────────────

PIXELS_PER_CM = 25.0

STATE_MESSAGES = {
    STATE_WAITING_NUM1:  "Step 1: Set finger distance, then PINCH (Index+Middle) to save Number 1",
    STATE_WAITING_OP:    "Step 2: Press +  -  *  or  / key on keyboard to choose operator",
    STATE_WAITING_NUM2:  "Step 3: Set new finger distance, then PINCH (Index+Middle) to save Number 2",
    STATE_SHOW_RESULT:   "Done! Press 'c' to clear and start a new calculation.",
}

def get_landmark_pt(landmarks, idx, w, h):
    return int(landmarks[idx].x * w), int(landmarks[idx].y * h)

def draw_ui(img, state, num1, op, num2, result):
    H, W = img.shape[:2]

    # Dark overlay bar at top
    cv2.rectangle(img, (0, 0), (W, 210), (20, 20, 20), cv2.FILLED)

    # Step banner
    msg = STATE_MESSAGES.get(state, "")
    cv2.putText(img, msg, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 255), 2)

    # Build equation display
    eq = ""
    if num1 is not None:
        eq += f"{num1:.1f} cm"
    if op:
        eq += f"  {op}  "
    if num2 is not None:
        eq += f"{num2:.1f} cm"
    if result is not None:
        eq += f"  =  {result:.2f} cm"

    # Equation text
    cv2.putText(img, eq if eq else "---", (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 4)

    # Finger mode reminder at bottom of bar
    cv2.putText(img, "Finger keys: 1=Index  2=Middle  3=Ring  4=Pinky  |  c=Clear  q=Quit",
                (20, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (150, 150, 150), 1)


def main():
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=1,
                           min_detection_confidence=0.75,
                           min_tracking_confidence=0.5)
    mp_draw = mp.solutions.drawing_utils

    cap = cv2.VideoCapture(0)
    cap.set(3, 1280)
    cap.set(4, 720)

    # State
    state        = STATE_WAITING_NUM1
    num1         = None
    op           = ""
    num2         = None
    result       = None

    target_finger_idx  = 8      # Landmark ID of the finger being measured (default: Index)
    target_finger_name = "Index"
    delay_counter = 0

    while True:
        ok, img = cap.read()
        if not ok:
            break

        img     = cv2.flip(img, 1)
        imgRGB  = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = hands.process(imgRGB)

        cm_dist = 0.0

        if results.multi_hand_landmarks:
            for lm in results.multi_hand_landmarks:
                mp_draw.draw_landmarks(img, lm, mp_hands.HAND_CONNECTIONS)
                h, w, _ = img.shape

                # ── Measurement fingers: Thumb (4) → chosen finger ──
                tx, ty   = get_landmark_pt(lm.landmark, 4, w, h)
                fx, fy   = get_landmark_pt(lm.landmark, target_finger_idx, w, h)
                cx, cy   = (tx + fx) // 2, (ty + fy) // 2

                # Draw measurement line
                cv2.circle(img, (tx, ty), 12, (0, 200, 255), cv2.FILLED)
                cv2.circle(img, (fx, fy), 12, (0, 200, 255), cv2.FILLED)
                cv2.line(img,   (tx, ty), (fx, fy), (0, 200, 255), 3)

                # Calculate distance
                pix = math.hypot(fx - tx, fy - ty)
                cm_dist = 0.0 if pix < 40 else round(pix / PIXELS_PER_CM, 2)

                # Color-coded center dot: green = touching (0 cm), yellow = measuring
                dot_color = (0, 255, 0) if pix < 40 else (0, 255, 255)
                cv2.circle(img, (cx, cy), 14, dot_color, cv2.FILLED)

                # Live reading near fingers
                cv2.putText(img, f"{cm_dist:.1f} cm",
                            (cx - 45, cy - 25),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 3)

                # Tracking mode label near thumb
                cv2.putText(img, f"Thumb → {target_finger_name}",
                            (tx - 30, ty - 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)

                # ── Pinch trigger: Index (8) + Middle (12) ──
                ix, iy = get_landmark_pt(lm.landmark, 8, w, h)
                mx, my = get_landmark_pt(lm.landmark, 12, w, h)
                trigger = math.hypot(mx - ix, my - iy)

                # Visual cue on trigger fingers
                trig_color = (0, 255, 0) if trigger < 35 else (200, 200, 200)
                cv2.circle(img, (ix, iy), 8, trig_color, cv2.FILLED)
                cv2.circle(img, (mx, my), 8, trig_color, cv2.FILLED)

                # Register pinch
                if trigger < 35 and delay_counter == 0:
                    if state == STATE_WAITING_NUM1:
                        num1 = cm_dist
                        state = STATE_WAITING_OP
                        print(f"[Saved] Number 1 = {num1:.1f} cm")
                    elif state == STATE_WAITING_NUM2:
                        num2 = cm_dist
                        # Compute result
                        if   op == '+': result = num1 + num2
                        elif op == '-': result = num1 - num2
                        elif op == '*': result = num1 * num2
                        elif op == '/': result = num1 / num2 if num2 != 0 else 0
                        state = STATE_SHOW_RESULT
                        print(f"[Saved] Number 2 = {num2:.1f} cm  →  Result = {result:.2f} cm")
                    delay_counter = 1

        # Delay debounce
        if delay_counter:
            delay_counter += 1
            if delay_counter > 25:
                delay_counter = 0

        # Draw HUD
        draw_ui(img, state, num1, op, num2, result)

        cv2.imshow("Distance Math Calculator", img)

        key = cv2.waitKey(1) & 0xFF

        if   key == ord('q'): break

        elif key == ord('c'):           # Clear everything
            state, num1, op, num2, result = STATE_WAITING_NUM1, None, "", None, None
            print("[Cleared]")

        elif key == ord('1'): target_finger_idx, target_finger_name = 8,  "Index"
        elif key == ord('2'): target_finger_idx, target_finger_name = 12, "Middle"
        elif key == ord('3'): target_finger_idx, target_finger_name = 16, "Ring"
        elif key == ord('4'): target_finger_idx, target_finger_name = 20, "Pinky"

        # Operators — only accepted in STATE_WAITING_OP
        elif state == STATE_WAITING_OP:
            if   key == ord('+'): op = '+'; state = STATE_WAITING_NUM2
            elif key == ord('-'): op = '-'; state = STATE_WAITING_NUM2
            elif key == ord('*'): op = '*'; state = STATE_WAITING_NUM2
            elif key == ord('/'): op = '/'; state = STATE_WAITING_NUM2

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()

