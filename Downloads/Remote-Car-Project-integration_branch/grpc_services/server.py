import grpc
from concurrent import futures
import time
import logging
import threading
import uuid
import asyncio
import subprocess
import sys
import os
import psutil
psutil.cpu_percent(interval=None)


from grpc_commands import commands_pb2
from grpc_commands import commands_pb2_grpc
from grpc_commands import webRTCsignaling_pb2
from grpc_commands import webRTCsignaling_pb2_grpc

from camera_streaming_sending.camera_stream_sender import CameraStreamSender

from config import CAR_IP, PAYLOAD_TYPE_CAR_CONTROL

import os

# Get the absolute path to the project root
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

# Build the full path to order_number.txt
order_number_path = os.path.join(project_root, 'control', 'udp', 'order_number.txt')


# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("grpc_signaling")

# Thread-safe storage for offers and answers
offers_lock = threading.Lock()
offers = {}  # {offer_id: {"sdp": str, "metadata": str, "created_at": timestamp, "used": bool}}
answers_lock = threading.Lock()
answers = {}  # {answer_id: {"offer_id": str, "sdp": str, "metadata": str, "created_at": timestamp}}

camera_sender = None
event_loop = None




class WebRTCSignalingServicer(webRTCsignaling_pb2_grpc.WebRTCSignalingServicer):
    def PublishOffer(self, request, context):
        # Publish a WebRTC offer
        with offers_lock:
            offer_id = str(uuid.uuid4())
            offers[offer_id] = {
                "sdp": request.sdp,
                "metadata": request.metadata,
                "created_at": int(time.time()),
                "used": False
            }
            logger.info(f"New offer published with ID: {offer_id}")

        return webRTCsignaling_pb2.OfferResponse(offer_id=offer_id, success=True)

    def PublishAnswer(self, request, context):
        # Publish an answer to a WebRTC offer
        offer_id = request.offer_id

        with offers_lock:
            if offer_id not in offers:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Offer not found")
                return webRTCsignaling_pb2.AnswerResponse(success=False)

            if offers[offer_id]["used"]:
                context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
                context.set_details("Offer already used")
                return webRTCsignaling_pb2.AnswerResponse(success=False)

        with answers_lock:
            answer_id = str(uuid.uuid4())
            answers[answer_id] = {
                "offer_id": offer_id,
                "sdp": request.sdp,
                "created_at": int(time.time())
            }
            logger.info(f"New answer published with ID: {answer_id} for offer: {offer_id}")

        return webRTCsignaling_pb2.AnswerResponse(answer_id=answer_id, success=True)

    def GetUnusedOffers(self, request, context):
        # Get all unused offers
        unused_offers = []

        with offers_lock:
            for offer_id, offer in offers.items():
                if not offer["used"]:
                    unused_offers.append(
                        webRTCsignaling_pb2.OffersList.OfferWithId(
                            offer_id=offer_id,
                            sdp=offer["sdp"],
                            metadata=offer["metadata"],
                            timestamp=offer["created_at"]
                        )
                    )

        logger.info(f"Returning {len(unused_offers)} unused offers")
        return webRTCsignaling_pb2.OffersList(offers=unused_offers)

    def GetAnswersForOffer(self, request, context):
        # Get all answers for a specific offer
        offer_id = request.offer_id

        with offers_lock:
            if offer_id not in offers:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Offer not found")
                return webRTCsignaling_pb2.AnswersList()

        offer_answers = []
        with answers_lock:
            for answer_id, answer in answers.items():
                if answer["offer_id"] == offer_id:
                    offer_answers.append(
                        webRTCsignaling_pb2.AnswersList.AnswerWithId(
                            answer_id=answer_id,
                            sdp=answer["sdp"],
                            timestamp=answer["created_at"]
                        )
                    )

        logger.info(f"Returning {len(offer_answers)} answers for offer: {offer_id}")
        return webRTCsignaling_pb2.AnswersList(answers=offer_answers)

    def MarkOfferUsed(self, request, context):
        # Mark an offer as used
        offer_id = request.offer_id

        with offers_lock:
            if offer_id not in offers:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Offer not found")
                return webRTCsignaling_pb2.MarkOfferUsedResponse(success=False)

            if offers[offer_id]["used"]:
                context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
                context.set_details("Offer already marked as used")
                return webRTCsignaling_pb2.MarkOfferUsedResponse(success=False)

            offers[offer_id]["used"] = True
            logger.info(f"Marked offer as used: {offer_id}")

        return webRTCsignaling_pb2.MarkOfferUsedResponse(success=True)


class CommandsService(commands_pb2_grpc.CommandsServiceServicer):
    def Heartbeat(self, request, context):
        # Simple heartbeat implementation
        return commands_pb2.Void()

    def GetCameraProtocols(self, request, context):
        return commands_pb2.SupportedStreamsReply(
            protocols=[commands_pb2.STREAM_PROTOCOL_WEB_RTC]
        )

    def StartCamera(self, request, context):
        # Start the camera stream when requested by client
        global camera_sender, event_loop
        logger.info(f"StartCamera request with protocol: {request.protocol}")

        if camera_sender:
            # Schedule the start operation in the asyncio event loop
            asyncio.run_coroutine_threadsafe(camera_sender.start(), event_loop)
            logger.info("Camera stream starting")
        else:
            logger.error("Camera sender not initialized")

        return commands_pb2.CamStreamStartReply(port=-1) # no port, webrtc does it itself, only 50051 is used for grpc

    def StopCamera(self, request, context):
        # Stop the camera stream when requested by client
        global camera_sender, event_loop
        logger.info(f"StopCamera request for port: {request.port}")

        if camera_sender:
            # Schedule the stop operation in the asyncio event loop
            asyncio.run_coroutine_threadsafe(camera_sender.stop(), event_loop)
            logger.info("Camera stream stopping")
        else:
            logger.error("Camera sender not initialized")

        return commands_pb2.Void()

    def ResetUdp(self, request, context):
        #set order number to 0 in udp sender and in receiver put last ordernumber with paykoad type 1 to -1
        logger.info("Resetting UDP sender and receiver")

        # Write RESET flag for sender
        reset_file = os.path.join(project_root, 'control', 'udp', 'reset_flag.txt')
        with open(reset_file, "w") as f:
            f.write("RESET")

        # Reset the receiver's last order numbers
        from control.udp import control_receiver
        control_receiver.last_order_numbers[PAYLOAD_TYPE_CAR_CONTROL] = -1

        logger.info("Reset done")
        return commands_pb2.Void()

    def GetProcessorStatus(self, request, context):
        # Get CPU utilization
        utilization = psutil.cpu_percent(interval=None)

        # Get CPU temperature (specific to Raspberry Pi)
        try:
            with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
                temp_str = f.read().strip()
                temp = int(temp_str) / 1000.0  # Convert from millidegree to degree
        except Exception as e:
            logger.warning(f"Failed to read temperature: {e}")
            temp = -1.0  # Return -1.0 if temperature can't be read

        return commands_pb2.ProcessorData(utilization=int(utilization), temp=int(temp))

    def GetBatteryStatus(self, request, context):
        return commands_pb2.BatteryData(has_battery=True, charge=80)

    def GetGeneralInformation(self, request, context):
        return commands_pb2.GeneralInformationData(
            group_name="Group 4",
            car_model="Generic",
            cameras=["HQ Camera"]
        )


def cleanup_old_data():
    # Remove old offers and answers periodically
    while True:
        time.sleep(300)  # Check every 5 minutes
        current_time = int(time.time())
        expiry_time = 60 * 60  # 1 hour expiry

        with offers_lock:
            expired_offers = [oid for oid, offer in offers.items()
                              if current_time - offer["created_at"] > expiry_time]
            for oid in expired_offers:
                del offers[oid]
            if expired_offers:
                logger.info(f"Cleaned up {len(expired_offers)} expired offers")

        with answers_lock:
            expired_answers = [aid for aid, answer in answers.items()
                               if current_time - answer["created_at"] > expiry_time]
            for aid in expired_answers:
                del answers[aid]
            if expired_answers:
                logger.info(f"Cleaned up {len(expired_answers)} expired answers")


def run_asyncio_loop(loop):
    # Run the asyncio event loop
    asyncio.set_event_loop(loop)
    loop.run_forever()


def start_grpc_server():
    global camera_sender, event_loop

    # Start the cleanup thread
    cleanup_thread = threading.Thread(target=cleanup_old_data, daemon=True)
    cleanup_thread.start()

    # Create and start asyncio event loop in a separate thread
    event_loop = asyncio.new_event_loop()
    loop_thread = threading.Thread(target=run_asyncio_loop, args=(event_loop,), daemon=True)
    loop_thread.start()

    # Create camera sender instance (but don't start it yet)
    server_address = CAR_IP + ":50051"
    camera_sender = CameraStreamSender(server_address)
    logger.info("Camera stream sender initialized")

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))

    # Add both services to the server
    commands_pb2_grpc.add_CommandsServiceServicer_to_server(CommandsService(), server)
    webRTCsignaling_pb2_grpc.add_WebRTCSignalingServicer_to_server(WebRTCSignalingServicer(), server)

    server.add_insecure_port('[::]:50051')
    server.start()
    print("Server started at port 50051")

    try:
        while True:
            time.sleep(3600)  # Sleep for a hour
    except KeyboardInterrupt:
        logger.info("Shutting down server...")

        # Stop camera stream if running
        if camera_sender:
            future = asyncio.run_coroutine_threadsafe(camera_sender.stop(), event_loop)
            future.result(timeout=5)  # Wait up to 5 seconds for clean shutdown

        # Stop the asyncio event loop
        if event_loop:
            event_loop.call_soon_threadsafe(event_loop.stop)

        server.stop(0)


if __name__ == "__main__":
    start_grpc_server()