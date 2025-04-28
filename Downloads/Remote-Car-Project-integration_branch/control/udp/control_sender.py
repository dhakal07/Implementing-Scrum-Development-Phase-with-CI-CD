import socket, struct, json, time, random
from control.protobuf_messages import controls_pb2
from control.inputs import keyboard
from control.inputs import gamepad
from control.inputs import wheel
from config import UDP_PORT, CAR_IP
import logging
import os
# ---- Manually set input method here ----
input_source = keyboard # Change to input_gamepad or input_wheel as needed
# ---- UDP setup ----

PAYLOAD_TYPE = 1
ORDER_FILE = "order_number.txt"
SEND_INTERVAL = 0.1

RESET_FILE = os.path.join(os.path.dirname(__file__), "reset_flag.txt")

def start_udp_sender():
    try:
        with open(ORDER_FILE, "r") as f:
            order_number = int(f.read().strip())
    except (FileNotFoundError, ValueError):
        order_number = random.randint(0, 65535)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send_packet(order_number,steer_angle, throttle):
        # Create protobuf message
        control = controls_pb2.CarControl(
            steer_angle=round(steer_angle, 2),
            throttle=round(throttle, 2)
        )
        logging.info("Sending control packet")
        payload = control.SerializeToString()
        data = struct.pack("!HB", order_number, PAYLOAD_TYPE) + payload
        sock.sendto(data, (CAR_IP, UDP_PORT))

        # print(f"Sent: steer={steer_angle}, throttle={throttle}, brake={brake}")
        order_number = (order_number + 1) % 65536
        with open(ORDER_FILE, "w") as f:
            f.write(str(order_number))
        return order_number
    # ---- Main loop ----
    try:
        while True:
            #check if reset was requested
            try:

                with open(RESET_FILE, "r") as f:
                    reset_flag = f.read().strip()
                    if reset_flag == "RESET":
                        print("Resetting order number to zero")
                        order_number = 0
                        with open(ORDER_FILE, "w") as f2:
                            f2.write(str(order_number))
                        with open(RESET_FILE, "w") as f3:
                            f3.write("") #clear flag
            except FileNotFoundError:
                pass
            steer_angle, throttle = input_source.get_input()
            order_number = send_packet(order_number,steer_angle, throttle)
            print(f"Order Number: {order_number} Steer: {steer_angle:.2f}°, Throttle: {throttle:.2f} ")

            time.sleep(SEND_INTERVAL)

    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        sock.close()
        if hasattr(input_source, 'cleanup'):
            input_source.cleanup()


if __name__ == "__main__":
    start_udp_sender()