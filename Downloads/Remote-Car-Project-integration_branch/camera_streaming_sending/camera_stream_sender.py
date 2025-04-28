import asyncio
import logging
import time
import grpc
import threading

import aiortc.codecs
from aiortc import RTCPeerConnection, RTCSessionDescription

from camera_streaming_sending.CameraRetriever import WebcamRetriever
from grpc_commands import webRTCsignaling_pb2
from grpc_commands import webRTCsignaling_pb2_grpc

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

RECONNECT_DELAY = 5  # seconds
BITRATE_DEFAULT = 10000

def adjust_sdp_bandwidth(sdp: str, video_bw_kbps: int) -> str:
    sdp_lines = sdp.split("\n")
    # Add bandwidth for video
    for i, line in enumerate(sdp_lines):
        if line.startswith("m=video"):
            # Insert bandwidth line after the video media line
            sdp_lines.insert(i + 1, f"b=AS:{video_bw_kbps}")
            break
    return "\n".join(sdp_lines)

class CameraStreamSender:
    def __init__(self, server_address="127.0.0.1:50051"):
        self.server_address = server_address
        self.running = False
        self.task = None
        self._started = False
        self.lock = threading.Lock()

    async def start(self):
        # Start the WebRTC camera stream
        with self.lock:
            if not self._started:
                logger.info("Starting camera stream")
                self._started = True
                self.running = True
                self.task = asyncio.create_task(self.run_with_reconnection())
                return self.task
            return self.task

    async def stop(self):
        # Stop the WebRTC camera stream
        with self.lock:
            if self._started:
                logger.info("Stopping camera stream")
                self._started = False
                self.running = False
                if self.task:
                    self.task.cancel()
                    try:
                        await self.task
                    except asyncio.CancelledError:
                        pass
                    self.task = None

    async def run_with_reconnection(self):
        # Run the stream with automatic reconnection
        while self.running:
            try:
                logger.info("Starting WebRTC streaming...")
                await self.connect_and_stream()
            except Exception as e:
                logger.error(f"Connection failed: {e}. Reconnecting in {RECONNECT_DELAY} seconds...")
                await asyncio.sleep(RECONNECT_DELAY)

    async def connect_and_stream(self):
        """Connect to the signaling server and stream video"""
        pc = None
        webcam_track = None
        channel = None
        offer_id = None
        connection_closed = False  # Flag to track connection state

        try:
            # Create a gRPC channel and stub
            channel = grpc.insecure_channel(self.server_address)
            stub = webRTCsignaling_pb2_grpc.WebRTCSignalingStub(channel)

            # Create WebRTC peer connection
            pc = RTCPeerConnection()

            # Monitor connection state
            @pc.on("connectionstatechange")
            async def on_connectionstatechange():
                nonlocal connection_closed
                logger.info(f"Connection state changed to: {pc.connectionState}")

                if pc.connectionState == "connected":
                    # Mark the offer as used once the connection is established
                    if offer_id:
                        try:
                            request = webRTCsignaling_pb2.MarkOfferUsedRequest(offer_id=offer_id)
                            await asyncio.get_event_loop().run_in_executor(
                                None, stub.MarkOfferUsed, request
                            )
                            logger.info(f"Marked offer {offer_id} as used")
                        except Exception as e:
                            logger.error(f"Failed to mark offer as used: {e}")

                # Set flag to terminate polling loop when connection is closed or failed
                if pc.connectionState in ["closed", "failed"]:
                    connection_closed = True

            # Initialize webcam
            webcam_track = WebcamRetriever()

            # Modify the H264 codec parameters
            aiortc.codecs.h264.MIN_BITRATE = BITRATE_DEFAULT / 2
            aiortc.codecs.h264.DEFAULT_BITRATE = BITRATE_DEFAULT
            aiortc.codecs.h264.MAX_BITRATE = BITRATE_DEFAULT * 2

            video_transceiver = pc.addTransceiver(
                webcam_track,
                direction="sendonly"
            )

            max_video_bitrate = 20 * 1000  # 20 Mbps
            # Create and set the local description
            offer = await pc.createOffer()
            await pc.setLocalDescription(offer)

            # Modify the SDP after it's set
            modified_sdp = adjust_sdp_bandwidth(pc.localDescription.sdp, max_video_bitrate)

            # Send the offer through WebRTCSignaling service
            logger.info("Publishing WebRTC offer")
            offer_request = webRTCsignaling_pb2.Offer(
                sdp=modified_sdp,
                metadata="camera_stream"
            )

            offer_response = await asyncio.get_event_loop().run_in_executor(
                None, stub.PublishOffer, offer_request
            )

            if not offer_response.success:
                raise Exception("Failed to publish WebRTC offer")

            offer_id = offer_response.offer_id
            logger.info(f"Offer published with ID: {offer_id}")

            # Poll for answers
            while self.running and not connection_closed:
                try:
                    # Skip polling if connection is closed or failed
                    if pc.connectionState in ["closed", "failed"]:
                        logger.info("Connection closed or failed, stopping polling for answers")
                        break

                    if pc.connectionState == "connected":
                        # Just monitor the connection when established
                        await asyncio.sleep(1)
                        continue

                    # Check for answers if not connected yet
                    request = webRTCsignaling_pb2.GetAnswersRequest(offer_id=offer_id)
                    answers_response = await asyncio.get_event_loop().run_in_executor(
                        None, stub.GetAnswersForOffer, request
                    )

                    if answers_response.answers:
                        # Make sure connection is still valid before processing answer
                        if pc.connectionState in ["closed", "failed"]:
                            logger.warning("Connection closed, not processing new answer")
                            break

                        # Process the first answer we haven't seen before
                        answer = answers_response.answers[0]
                        logger.info(f"Received answer with ID: {answer.answer_id}")

                        # Set remote description
                        rtc_answer = RTCSessionDescription(sdp=answer.sdp, type="answer")
                        await pc.setRemoteDescription(rtc_answer)
                        logger.info("Connection established, streaming video...")

                    # Short delay before checking again
                    await asyncio.sleep(1)

                except Exception as e:
                    if "Cannot handle answer in signaling state \"closed\"" in str(e):
                        logger.warning("Connection closed, stopping answer polling")
                        break
                    else:
                        logger.error(f"Error while polling for answers: {e}")
                        await asyncio.sleep(1)

        except Exception as e:
            logger.error(f"Error in connection: {e}")
            raise
        finally:
            # Clean up webcam resources
            if webcam_track:
                webcam_track.stop()

            # Clean up peer connection
            if pc:
                await pc.close()

            # Close gRPC channel
            if channel:
                channel.close()

# For standalone usage
if __name__ == "__main__":
    print("This module should be imported, not run directly.")