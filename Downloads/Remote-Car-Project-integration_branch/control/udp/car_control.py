# car_control.py
import RPi.GPIO as GPIO
import time
import logging

# GPIO pin numbers (adjust as needed)
SERVO_PIN = 13        # For steering (PWM)
MOTOR_PWM_PIN = 12     # For ESC (PWM)

GPIO.setmode(GPIO.BCM)
GPIO.setup(SERVO_PIN, GPIO.OUT)
GPIO.setup(MOTOR_PWM_PIN, GPIO.OUT)

# Setup PWM
servo_pwm = GPIO.PWM(SERVO_PIN, 50)   # 50Hz for servo
motor_pwm = GPIO.PWM(MOTOR_PWM_PIN, 50)  # ESC usually also expects 50Hz

servo_pwm.start(7.5)  # Neutral position (center)
motor_pwm.start(7.5)  # Neutral throttle (no movement)

def set_steering_angle(angle):
    # raw_angle from -1 (left) to 1 (right)
    mapped_angle = (angle * 90 ) + 90
    print("Setting steering angle: " + str(angle))
    duty = 5 + (mapped_angle / 180.0 ) * 5
    servo_pwm.ChangeDutyCycle(duty)

def set_motor_speed(throttle):
    """
    throttle: 0.0 to 1.0 (forward)
    throttle: -1.0 to 0 (reverse, optional)
    """
    throttle = max(-1.0, min(1.0, throttle))


    if throttle < 0:
        duty = 6.5 + (throttle * 1.0)  # Reverse: 7.5 to 6.5
    elif throttle > 0:
        duty = 8 + (throttle * 1.0)  # Forward: 7.5 to 10
    else:
        duty = 7.5  # Neutral

    motor_pwm.ChangeDutyCycle(duty)
    print("Throttle: %.2f | Duty: %.2f" % (throttle, duty))


def apply_brake():
    # ESC has no brake, simulate by cutting throttle
    servo_pwm.ChangeDutyCycle(6.5)

def cleanup():
    servo_pwm.stop()
    motor_pwm.stop()
    GPIO.cleanup()
