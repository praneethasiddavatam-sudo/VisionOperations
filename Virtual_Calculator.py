import cv2
import mediapipe as mp
import time

class Button:
    def __init__(self, pos, width, height, value):
        self.pos = pos
        self.width = width
        self.height = height
        self.value = value

    def draw(self, img):
        cv2.rectangle(img, self.pos, (self.pos[0] + self.width, self.pos[1] + self.height),
                      (225, 225, 225), cv2.FILLED)
        cv2.rectangle(img, self.pos, (self.pos[0] + self.width, self.pos[1] + self.height),
                      (50, 50, 50), 3)
        # Center the text a bit depending on button size
        text_x = self.pos[0] + (self.width // 2) - 15
        text_y = self.pos[1] + (self.height // 2) + 15
        # Adjust position for the "Clear" button to be more centered
        if self.value == "Clear":
            text_x = self.pos[0] + (self.width // 2) - 60
            
        cv2.putText(img, self.value, (text_x, text_y), cv2.FONT_HERSHEY_PLAIN,
                    3, (50, 50, 50), 3)

    def checkClick(self, x, y):
        if self.pos[0] < x < self.pos[0] + self.width and \
                self.pos[1] < y < self.pos[1] + self.height:
            return True
        return False

# Initialize MediaPipe Hands
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(static_image_mode=False, max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.5)
mp_draw = mp.solutions.drawing_utils

# Create Buttons for the Calculator
buttonListValues = [['7', '8', '9', '*'],
                    ['4', '5', '6', '-'],
                    ['1', '2', '3', '+'],
                    ['0', '/', '.', '=']]

buttonList = []
for x in range(4):
    for y in range(4):
        xpos = x * 100 + 100
        ypos = y * 100 + 150
        buttonList.append(Button((xpos, ypos), 100, 100, buttonListValues[y][x]))

# Clear Button
buttonList.append(Button((100, 550), 400, 60, "Clear"))

# Webcam Setup
cap = cv2.VideoCapture(0)
# Setting larger resolution for better interaction
cap.set(3, 1280)  # Width
cap.set(4, 720)   # Height

equation = ''
delay_counter = 0

while True:
    success, img = cap.read()
    if not success:
        print("Ignoring empty camera frame.")
        break
    
    # Flip the image horizontally for a later selfie-view display
    img = cv2.flip(img, 1) 
    imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    # Process the image and find hands
    results = hands.process(imgRGB)
    
    # Draw Calculator Display bounding box
    cv2.rectangle(img, (100, 50), (500, 150), (225, 225, 225), cv2.FILLED)
    cv2.rectangle(img, (100, 50), (500, 150), (50, 50, 50), 3)
    # Draw equation text
    cv2.putText(img, equation, (110, 120), cv2.FONT_HERSHEY_PLAIN, 4, (50, 50, 50), 4)

    # Draw all the buttons on the image
    for button in buttonList:
        button.draw(img)

    # Check for Hand Landmarks
    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            # Draw Hand landmarks
            mp_draw.draw_landmarks(img, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            
            h, w, c = img.shape
            # Tip of the Index Finger
            x1, y1 = int(hand_landmarks.landmark[8].x * w), int(hand_landmarks.landmark[8].y * h)
            # Tip of the Middle Finger
            x2, y2 = int(hand_landmarks.landmark[12].x * w), int(hand_landmarks.landmark[12].y * h)
            
            # Check if any button is hovered over when there is no click delay
            if delay_counter == 0:
                for button in buttonList:
                    if button.checkClick(x1, y1):
                        # Highlight button when hovering
                        cv2.rectangle(img, button.pos, (button.pos[0] + button.width, button.pos[1] + button.height),
                                      (175, 175, 175), cv2.FILLED)
                        
                        text_x = button.pos[0] + (button.width // 2) - 15
                        text_y = button.pos[1] + (button.height // 2) + 15
                        if button.value == "Clear":
                            text_x = button.pos[0] + (button.width // 2) - 60
                            
                        cv2.putText(img, button.value, (text_x, text_y), cv2.FONT_HERSHEY_PLAIN,
                                    3, (0, 0, 0), 3)
                        
                        # Calculate distance between index and middle finger tips
                        # If they are close to each other, register a "click"
                        length = ((x2 - x1)**2 + (y2 - y1)**2)**0.5
                        
                        # Threshold for clicking
                        if length < 50:
                            # Perform button action
                            if button.value == '=':
                                try:
                                    equation = str(eval(equation))
                                except Exception as e:
                                    equation = "Error"
                            elif button.value == 'Clear':
                                equation = ''
                            else:
                                if equation == "Error":
                                    equation = ''
                                equation += button.value
                            # Start delay to avoid multiple registrations for a single click
                            delay_counter = 1
                            
    # Handle delay counter to prevent debounce (multiple accidental clicks)
    if delay_counter != 0:
        delay_counter += 1
        if delay_counter > 15:  # Adjust this frame count if clicking is too slow/fast
            delay_counter = 0

    # Show Image
    cv2.imshow("AI Virtual Calculator", img)
    
    # Quit condition: Press 'q'
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
