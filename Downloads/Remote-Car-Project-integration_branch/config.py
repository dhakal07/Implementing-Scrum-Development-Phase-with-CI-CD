#config.py


CAR_IP = "10.8.0.4"

GRPC_PORT = 50051                # Port used for gRPC signaling and RPC
GRPC_ADDRESS = f"{CAR_IP}:{GRPC_PORT}"

#UDP Control
UDP_PORT = 2070
PAYLOAD_TYPE_CAR_CONTROL = 1    # Identifier for car control payloads
