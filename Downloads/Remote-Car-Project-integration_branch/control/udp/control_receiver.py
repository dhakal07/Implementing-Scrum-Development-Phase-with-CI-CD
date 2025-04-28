import random
import socket
import struct
from control.protobuf_messages import controls_pb2
from control.udp import car_control
import atexit
from config import CAR_IP, UDP_PORT, PAYLOAD_TYPE_CAR_CONTROL
atexit.register(car_control.cleanup)
server_socket = None
# Store last received order number per payload type to avoid replaying old packets
last_order_numbers = {}

def start_udp_receiver():

    global server_socket

    # Create and bind UDP socket
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_socket.bind((CAR_IP, UDP_PORT))

    print(f"UDP server listening on {CAR_IP}:{UDP_PORT}")



    # Main loop to receive and handle UDP packets
    while True:
        print("Waiting for data...")
        data, addr = server_socket.recvfrom(1024)  # Blocking call to receive up to 1024 bytes
        handle_udp_packet(data, addr)


def handle_udp_packet(data, addr):
    if len(data) < 3:
        return  # Ignore malformed packets (less than 3 bytes)

    # Unpack the first 3 bytes: 2 bytes for order number, 1 byte for payload type
    order_number, payload_type = struct.unpack("!HB", data[:3])
    payload = data[3:]  # Remaining data is the actual payload

    # Check for outdated or duplicate packets using order number tracking
    if payload_type in last_order_numbers:
        last_order = last_order_numbers[payload_type]
        if last_order > 65503 and order_number < 32:
            pass  # Handle wraparound case near 65535
        elif order_number <= last_order:
            return  # Ignore stale packets

    # Update last seen order number for this payload type
    last_order_numbers[payload_type] = order_number

    # Handle car control command payload
    if payload_type == PAYLOAD_TYPE_CAR_CONTROL:
        try:
            control = controls_pb2.CarControl()
            control.ParseFromString(payload)

            steer = control.steer_angle
            throttle = control.throttle



            #car_control.set_steering_angle(steer)
            #car_control.set_motor_speed(throttle)
            print(f"[{addr}] Steer Angle: {steer:.2f}°, Throttle: {throttle:.2f}")



        except Exception as e:
            print(f"❌ Failed to decode protobuf payload: {e}")

    # Send acknowledgment response back to client
    server_socket.sendto(b"Message received", addr)

if __name__ == "__main__":
    start_udp_receiver()