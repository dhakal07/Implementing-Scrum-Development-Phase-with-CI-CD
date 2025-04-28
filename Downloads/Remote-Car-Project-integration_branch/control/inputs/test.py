import time
from keyboard import get_input, cleanup

print("Press W/S or ↑/↓ to control throttle.")
print("Press A/D or ←/→ to steer.")
print("Press Ctrl+C to stop.")

try:
    while True:
        steer, throttle = get_input()
        print(f"Steer: {steer:.2f}, Throttle: {throttle:.2f}")
        time.sleep(0.2)  # reduce spam
except KeyboardInterrupt:
    print("Stopped.")
    cleanup()