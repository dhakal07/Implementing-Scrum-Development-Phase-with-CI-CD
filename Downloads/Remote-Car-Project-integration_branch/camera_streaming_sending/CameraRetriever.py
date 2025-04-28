# camera-streaming-sending/CameraRetriever.py
import asyncio
import time
import fractions
import cv2
import numpy as np
from av import VideoFrame
from aiortc import VideoStreamTrack
from picamera2 import Picamera2


class WebcamRetriever(VideoStreamTrack):
    def __init__(self, width=1920, height=1080, fps=30) -> None:
        super().__init__()

        # Initialize picamera2
        self.camera = Picamera2()

        # Configure camera
        self._width = width
        self._height = height
        self._fps = fps
        self._frame_interval = 1 / fps

        # Create camera configuration
        config = self.camera.create_still_configuration(
            main={"size": (width, height), "format": "RGB888"},
            controls={"FrameDurationLimits": (int(1000000 / fps), int(1000000 / fps))}
        )
        self.camera.configure(config)

        # Start camera
        self.camera.start()

        # Allow camera to warm up
        time.sleep(2)

        self._last_frame_time = time.time()
        self._start = time.time()

    def set_resolution(self, width, height):
        # Dynamically change resolution while streaming
        self._width = width
        self._height = height

        # Need to reconfigure camera to change resolution
        self.camera.stop()
        config = self.camera.create_still_configuration(
            main={"size": (width, height), "format": "RGB888"},
            controls={"FrameDurationLimits": (int(1000000 / self._fps), int(1000000 / self._fps))}
        )
        self.camera.configure(config)
        self.camera.start()
        return True

    def set_fps(self, fps):
        # Change framerate while streaming
        if 1 <= fps <= 60:
            self._fps = fps
            self._frame_interval = 1 / fps

            # Update camera frame rate
            self.camera.set_controls({"FrameDurationLimits": (int(1000000 / fps), int(1000000 / fps))})
            return True
        return False

    async def recv(self) -> VideoFrame:
        # Framerate control
        current_time = time.time()
        elapsed = current_time - self._last_frame_time
        if elapsed < self._frame_interval:
            await asyncio.sleep(self._frame_interval - elapsed)

        # Capture frame from Pi Camera
        frame = await asyncio.to_thread(self.camera.capture_array)

        # Convert RGB to BGR for compatibility with aiortc
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        # Update timing for framerate control
        self._last_frame_time = time.time()

        # Create VideoFrame
        video_frame = VideoFrame.from_ndarray(frame, format="rgb24")
        pts = int((time.time() - self._start) * 90000)
        video_frame.pts = pts
        video_frame.time_base = fractions.Fraction(1, 90000)
        return video_frame

    def stop(self):
        # Release camera resources
        if hasattr(self, 'camera'):
            self.camera.stop()
            self.camera.close()
            self.camera = None
        print("PiCamera resources released")