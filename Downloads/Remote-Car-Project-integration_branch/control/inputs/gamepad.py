import pygame
import math
_joystick = None
_initialized = False

def _init_controller():
    global _joystick, _initialized
    if not _initialized:
        pygame.init()
        pygame.joystick.init()
        if pygame.joystick.get_count() == 0:
            print("❌ No controller detected!")
            exit()
        _joystick = pygame.joystick.Joystick(0)
        _joystick.init()
        print("Controller connected:", _joystick.get_name())
        print("Using Left Stick for steering, RT for throttle, LT for brake")
        _initialized = True

def get_input():
    _init_controller()
    pygame.event.pump()

    x_axis = _joystick.get_axis(0)
    y_axis = _joystick.get_axis(1)
    rt_axis = _joystick.get_axis(5)  # usually Right Trigger
    lt_axis = _joystick.get_axis(2)  # usually Left Trigger

    # Steering
    deadzone = 0.1
    magnitude = math.sqrt(x_axis ** 2 + y_axis ** 2)
    if magnitude > deadzone:
        raw_angle = -1 * round(math.degrees(math.atan2(y_axis, x_axis)))
        if raw_angle >= 0:
            angle = abs(180 - raw_angle)
        else:
            angle = abs(180 + raw_angle)
    else:
        angle = 90  # Center

    # Throttle and Brake
    throttle = rt_axis + lt_axis  # brake is negative, so it subtracts from throttle

    # Optional: ignore tiny noise values
    if abs(throttle) < 0.1:
        throttle = 0.0

    # Clamp to valid range
    throttle = max(-1.0, min(1.0, throttle))
    print("angle:" , angle)
    return angle, throttle


def cleanup():
    if _initialized:
        pygame.quit()