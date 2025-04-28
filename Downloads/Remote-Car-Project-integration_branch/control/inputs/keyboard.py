import pygame

# Fixed angle definitions
LEFT_ANGLE = 0
CENTER_ANGLE = 90
RIGHT_ANGLE = 180
_initialized = False

def _init_keyboard():
    global _initialized
    if not _initialized:
        pygame.init()
        pygame.display.set_mode((300, 100))  # just needed to capture input
        pygame.display.set_caption("Keyboard Input")
        _initialized = True

def get_input():
    _init_keyboard()
    pygame.event.pump()

    keys = pygame.key.get_pressed()

    # Log pressed keys
    pressed_keys = []
    if keys[pygame.K_a]:
        pressed_keys.append("A")
    if keys[pygame.K_d]:
        pressed_keys.append("D")
    if keys[pygame.K_LEFT]:
        pressed_keys.append("←")
    if keys[pygame.K_RIGHT]:
        pressed_keys.append("→")
    if keys[pygame.K_w]:
        pressed_keys.append("W")
    if keys[pygame.K_UP]:
        pressed_keys.append("↑")
    if keys[pygame.K_s]:
        pressed_keys.append("S")
    if keys[pygame.K_DOWN]:
        pressed_keys.append("↓")

    if pressed_keys:
        print("Pressed keys:", ", ".join(pressed_keys))

    # --- Steering ---
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:
        steer_angle = LEFT_ANGLE
    elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
        steer_angle = RIGHT_ANGLE
    else:
        steer_angle = CENTER_ANGLE

    # --- Throttle ---
    if keys[pygame.K_w] or keys[pygame.K_UP]:
        throttle = 0.7
    elif keys[pygame.K_s] or keys[pygame.K_DOWN]:
        throttle = -1.0
    else:
        throttle = 0.0


    steer_angle = (steer_angle - 90) / 90
    return steer_angle, throttle

def cleanup():
    if _initialized:
        pygame.quit()