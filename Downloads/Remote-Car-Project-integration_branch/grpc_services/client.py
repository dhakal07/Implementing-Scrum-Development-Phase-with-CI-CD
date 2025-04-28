import argparse
import logging
import sys
import os
import asyncio
import grpc
import time
import threading

from grpc_commands import commands_pb2
from grpc_commands import commands_pb2_grpc
from config import CAR_IP, GRPC_PORT

from camera_streaming_receiving.camera_stream_receiver import CameraStreamReceiver

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_processor_status(server_address):
    channel = grpc.insecure_channel(server_address)
    stub = commands_pb2_grpc.CommandsServiceStub(channel)
    response = stub.GetProcessorStatus(commands_pb2.Void())
    print(f"CPU Utilization: {response.utilization}%")
    print(f"CPU Temperature: {response.temp}°C")
    channel.close()


def start_camera(server_address):
    # Send StartCamera command to server
    logger.info(f"Connecting to gRPC server at {server_address}")

    try:
        # Create gRPC channel and stub
        channel = grpc.insecure_channel(server_address)
        stub = commands_pb2_grpc.CommandsServiceStub(channel)

        # Generate unique client ID
        client_id = f"client-{int(time.time())}"
        metadata = [('client_id', client_id)]

        # Send StartCamera request
        logger.info("Sending StartCamera command to server...")
        request = commands_pb2.CamStreamStartRequest(
            protocol=commands_pb2.STREAM_PROTOCOL_WEB_RTC,
            camera_index=0
        )

        response = stub.StartCamera(request, metadata=metadata)
        logger.info(f"Camera started successfully on port: {response.port}")

        # Give the camera stream some time to initialize
        time.sleep(2)

        return True
    except Exception as e:
        logger.error(f"Failed to start camera: {e}")
        return False
    finally:
        if 'channel' in locals():
            channel.close()


async def run_client(server_address):
    # Initialize and run the WebRTC client
    # Create camera stream receiver
    receiver = CameraStreamReceiver(server_address)

    try:
        # Start the receiver
        await receiver.start()

        # Keep the client running until manually stopped
        while True:
            await asyncio.sleep(1)
    finally:
        # Stop the receiver
        await receiver.stop()


def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='WebRTC Camera Client')
    parser.add_argument('--server', default=CAR_IP, help='gRPC server IP address')
    parser.add_argument('--port', default=GRPC_PORT, type=int, help='gRPC server port')
    parser.add_argument('--no-start', action='store_true',
                        help='Skip sending StartCamera command')
    args = parser.parse_args()

    server_address = f"{args.server}:{args.port}"

    # First, start the camera on the server (unless --no-start is specified)
    if not args.no_start:
        if not start_camera(server_address):
            logger.warning("Continuing without starting camera...")
    test_processor_status(server_address)
    try:
        # Run the WebRTC client
        asyncio.run(run_client(server_address))
    except KeyboardInterrupt:
        logger.info("Client stopped by user")

def start_grpc_client():
    main()
if __name__ == "__main__":
    start_grpc_client()