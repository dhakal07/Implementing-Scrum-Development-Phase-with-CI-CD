import pygame

# Calibrated steering range for your wheel
min_steer = -0.33
max_steer = 0.30

_joystick = None
_initialized = False


def _init_wheel():
    global _joystick, _initialized
    if not _initialized:
        pygame.init()
        pygame.joystick.init()
        if pygame.joystick.get_count() == 0:
            print("❌ No steering wheel detected!")
            exit()
        _joystick = pygame.joystick.Joystick(0)
        _joystick.init()
        print("🕹️ Steering wheel connected:", _joystick.get_name())
        print("Using Wheel Axis for steering, Pedals for throttle and brake")
        _initialized = True


def get_input():
    _init_wheel()
    pygame.event.pump()

    # Axis mapping (adjust if needed for your wheel setup)
    steer_raw = _joystick.get_axis(0)  # Steering wheel (X axis)
    gas_raw = _joystick.get_axis(2)  # Gas pedal
    brake_raw = _joystick.get_axis(1)  # Brake pedal

    # (gas adds positive, brake adds negative)0
    throttle = gas_raw + brake_raw

    # Clamp and remap to 0–180°
    steer_clamped = max(min_steer, min(max_steer, steer_raw))
    steer_angle = (steer_clamped - min_steer) / (max_steer - min_steer) * 180
    steer_angle = round(steer_angle, 2)

    return steer_angle, throttle


def cleanup():
    if _initialized:
        pygame.quit()