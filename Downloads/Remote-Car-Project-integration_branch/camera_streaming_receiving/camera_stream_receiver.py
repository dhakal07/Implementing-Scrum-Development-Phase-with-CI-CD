import os
import cv2
import asyncio
import logging
import time
import grpc
import threading

from aiortc import RTCPeerConnection, RTCSessionDescription, MediaStreamTrack

from grpc_commands import webRTCsignaling_pb2, commands_pb2_grpc, commands_pb2
from grpc_commands import webRTCsignaling_pb2_grpc

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

RECONNECT_DELAY = 20  # seconds
os.environ["QT_QPA_PLATFORM"] = "xcb"  # For Linux GUI


class VideoStreamDisplay:
    def __init__(self):
        self.is_running = False
        self.window_name = "WebRTC Video Stream"
        logger.info("VideoStreamDisplay initialized")

        try:
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
            logger.info("OpenCV window created successfully")
        except Exception as e:
            logger.error(f"Could not open video window: {e}")
            self.is_running = False

    async def display_video(self, track):
        logger.info("Starting video display")
        self.is_running = True
        frame_count = 0
        start_time = asyncio.get_event_loop().time()

        try:
            while self.is_running:
                frame = await track.recv()
                img = frame.to_ndarray(format="bgr24")

                # Display frame
                cv2.imshow(self.window_name, img)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    logger.info("User requested exit")
                    self.is_running = False
                    break

                # Calculate and log FPS every 100 frames
                frame_count += 1
                if frame_count % 100 == 0:
                    elapsed = asyncio.get_event_loop().time() - start_time
                    fps = frame_count / elapsed
                    logger.info(f"Receiving at {fps:.2f} FPS")
        except Exception as e:
            logger.error(f"Error in video display: {e}")
        finally:
            cv2.destroyWindow(self.window_name)
            self.is_running = False


class WebRTCSignalingClient:
    def __init__(self, server_address):
        self.server_address = server_address
        self.channel = None
        self.stub = None
        self.running = True
        self.processed_offer_ids = set()

    def connect(self):
        """Connect to gRPC server and initialize the stub"""
        try:
            self.channel = grpc.insecure_channel(self.server_address)
            self.stub = webRTCsignaling_pb2_grpc.WebRTCSignalingStub(self.channel)
            logger.info(f"Connected to gRPC server at {self.server_address}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to gRPC server: {e}")
            return False

    def get_unused_offers(self):
        # Poll for pending WebRTC offers using the gRPC
        try:
            request = webRTCsignaling_pb2.GetUnusedOffersRequest()
            response = self.stub.GetUnusedOffers(request)

            # Filter out offers we've already processed
            new_offers = [
                offer for offer in response.offers
                if offer.offer_id not in self.processed_offer_ids
            ]

            return new_offers
        except grpc.RpcError as e:
            logger.error(f"Error getting unused offers: {e}")
            # Re-raise gRPC specific errors to trigger reconnection
            raise
        except Exception as e:
            logger.error(f"Unexpected error getting unused offers: {e}")
            return []

    def publish_answer(self, offer_id, sdp):
        # Send WebRTC answer
        try:
            answer_request = webRTCsignaling_pb2.Answer(
                offer_id=offer_id,
                sdp=sdp
            )
            response = self.stub.PublishAnswer(answer_request)
            logger.info(f"Answer published with ID: {response.answer_id}")
            return response.success
        except Exception as e:
            logger.error(f"Error publishing answer: {e}")
            return False

    def mark_offer_used(self, offer_id):
        # Mark an offer as used once connection is established
        try:
            request = webRTCsignaling_pb2.MarkOfferUsedRequest(offer_id=offer_id)
            response = self.stub.MarkOfferUsed(request)
            logger.info(f"Offer {offer_id} marked as used: {response.success}")
            return response.success
        except Exception as e:
            logger.error(f"Error marking offer as used: {e}")
            return False

    def cleanup(self):
        """Clean up resources"""
        self.running = False
        if self.channel:
            self.channel.close()


class CameraStreamReceiver:
    def __init__(self, server_address):
        self.server_address = server_address
        self.signaling_client = WebRTCSignalingClient(server_address)
        self.display = VideoStreamDisplay()
        self.pc = None
        self.display_task = None
        self.current_offer_id = None
        self.running = False
        self.task = None

    async def start(self):
        # Start the WebRTC camera stream receiver
        if self.running:
            return self.task

        self.running = True
        self.task = asyncio.create_task(self.run_with_reconnection())
        return self.task

    async def stop(self):
        # Stop the WebRTC camera stream receiver
        if not self.running:
            return

        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass

        # Cleanup resources
        if self.display_task:
            self.display_task.cancel()
            try:
                await self.display_task
            except asyncio.CancelledError:
                pass

        # Clean up the peer connection
        if self.pc:
            await self.pc.close()

        # Cleanup signaling client
        self.signaling_client.cleanup()

        logger.info("Camera stream receiver stopped")

    async def connect_and_receive(self):
        # Connect to WebRTC sender and display video
        logger.info("Starting WebRTC connection process")

        try:
            # Connect to gRPC server
            if not self.signaling_client.connect():
                logger.error("Failed to connect to gRPC server")
                return

            # Wait for an offer from the sender
            while self.running:
                try:
                    logger.info("Polling for WebRTC offers...")
                    offers = self.signaling_client.get_unused_offers()

                    if offers:
                        # Take the first available offer
                        offer = offers[0]
                        self.current_offer_id = offer.offer_id
                        logger.info(f"Received WebRTC offer with ID: {self.current_offer_id}")

                        # Remember this offer to avoid processing it again
                        self.signaling_client.processed_offer_ids.add(self.current_offer_id)
                        break

                    await asyncio.sleep(5)  # Poll every 5 seconds

                except grpc.RpcError:
                    # Server connection issue - exit to trigger reconnection
                    logger.warning("gRPC server connection lost, reconnecting...")
                    return

            self.pc = RTCPeerConnection()
            connection_established = asyncio.Event()

            @self.pc.on("connectionstatechange")
            async def on_connectionstatechange():
                logger.info(f"Connection state changed to: {self.pc.connectionState}")
                if self.pc.connectionState == "connected":
                    connection_established.set()
                    # Mark offer as used
                    if self.current_offer_id:
                        self.signaling_client.mark_offer_used(self.current_offer_id)
                elif self.pc.connectionState == "failed":
                    logger.error("WebRTC connection failed")

            @self.pc.on("track")
            def on_track(track):
                if track.kind == "video":
                    logger.info("Video track received")
                    self.display_task = asyncio.create_task(self.display.display_video(track))

            # Set up connection
            logger.info("Setting remote description from offer")
            rtc_offer = RTCSessionDescription(sdp=offer.sdp, type="offer")
            await self.pc.setRemoteDescription(rtc_offer)

            logger.info("Creating answer")
            answer = await self.pc.createAnswer()
            await self.pc.setLocalDescription(answer)

            # Send answer via gRPC
            success = self.signaling_client.publish_answer(self.current_offer_id, self.pc.localDescription.sdp)
            if not success:
                logger.error("Failed to publish answer")
                return

            logger.info("Waiting for connection to be established...")
            # Wait for connection to be established (with timeout)
            try:
                await asyncio.wait_for(connection_established.wait(), 10)
                logger.info("Connection established, receiving video stream...")
            except asyncio.TimeoutError:
                logger.warning("Connection timeout, but continuing anyway")

            # Keep connection alive while display is running
            while self.display.is_running and self.running:
                if self.pc.connectionState == "failed":
                    logger.error("Connection failed, reconnecting...")
                    break
                await asyncio.sleep(1)

        except Exception as e:
            logger.error(f"Error in connection: {e}")
            raise

    async def ensure_camera_started(self):
        # Send StartCamera command to server and return success status
        try:
            # Create a temporary channel for the command
            channel = grpc.insecure_channel(self.server_address)
            stub = commands_pb2_grpc.CommandsServiceStub(channel)

            # First try a heartbeat to check if server is available
            try:
                stub.Heartbeat(commands_pb2.Void(), timeout=5)
                logger.info("Server is available")
            except grpc.RpcError:
                logger.warning("Server unavailable - will retry later")
                return False

            # Send StartCamera request
            logger.info("Sending StartCamera command...")
            request = commands_pb2.CamStreamStartRequest(
                protocol=commands_pb2.STREAM_PROTOCOL_WEB_RTC,
                camera_index=0
            )

            response = stub.StartCamera(request)
            logger.info(f"Camera started on port: {response.port}")

            # Allow time for server to publish offer
            await asyncio.sleep(1)
            return True
        except Exception as e:
            logger.error(f"Failed to start camera: {e}")
            return False
        finally:
            if 'channel' in locals():
                channel.close()

    async def run_with_reconnection(self):
        # Run the receiver with automatic reconnection and camera restart
        while self.running:
            try:
                # Try to send StartCamera command first
                success = await self.ensure_camera_started()
                if not success:
                    logger.warning("Could not start camera, will retry...")
                    await asyncio.sleep(RECONNECT_DELAY)
                    continue

                # Now attempt to establish WebRTC connection
                logger.info("Starting WebRTC receiving...")
                await self.connect_and_receive()
            except Exception as e:
                logger.error(f"Connection failed: {e}. Reconnecting in {RECONNECT_DELAY} seconds...")
                await asyncio.sleep(RECONNECT_DELAY)

            # Short delay before reconnection attempt
            await asyncio.sleep(1)



if __name__ == "__main__":
    print("Can't run this script directly. It is a module for the camera stream receiver.")