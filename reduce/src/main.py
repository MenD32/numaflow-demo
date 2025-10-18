import os
from collections.abc import AsyncIterable
import logging
from pynumaflow.reducer import Messages, Message, Datum, Metadata, ReduceAsyncServer, Reducer
from typing import List
from dataclasses import dataclass
import struct
import cv2
import numpy as np
import json

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

VIDEO_FPS = 30.0  
VIDEO_WIDTH = 640
VIDEO_HEIGHT = 480

FOURCC = cv2.VideoWriter_fourcc(*'mp4v')  # type: ignore


@dataclass
class Frame:
    index: int
    data: bytes

class ReduceCounter(Reducer):
    def __init__(self):
        self.frames: List[Frame] = []

    def add_frame(self, frame: Frame):
        self.frames.append(frame)
        img_path = f"/videos/frame_{frame.index}.jpg"
        try:
            with open(img_path, "wb") as f:
                f.write(frame.data)
            logger.debug(f"Wrote frame file {img_path}")
        except Exception as e:
            logger.error(f"Failed to write frame file {img_path}: {e}")
        
    def build_video(self, output_path: str):
        sorted_frames = sorted(self.frames, key=lambda f: f.index)

        out = cv2.VideoWriter(
            output_path, 
            FOURCC, 
            VIDEO_FPS, 
            (VIDEO_WIDTH, VIDEO_HEIGHT)
        )
        
        if not out.isOpened():
             logging.error("VideoWriter failed to initialize. Check if FFmpeg/codec is available.")
             raise IOError("VideoWriter initialization failed.")

        for frame in sorted_frames:

            frame_image = None

            try:
                np_array = np.frombuffer(frame.data, np.uint8)
                frame_image = cv2.imdecode(np_array, cv2.IMREAD_COLOR)
                
                if frame_image is None:
                    raise ValueError("cv2.imdecode failed to decode image bytes.")
                    
            except Exception as e:
                logging.error(f"Failed to convert bytes to OpenCV image: {e}")

            if frame_image is None:
                logging.warning(f"Skipping frame {frame.index} due to decoding failure.")
                continue

            if frame_image.shape[1] != VIDEO_WIDTH or frame_image.shape[0] != VIDEO_HEIGHT:
                logging.warning(f"Resizing frame {frame.index} to match target resolution.")
                frame_image = cv2.resize(frame_image, (VIDEO_WIDTH, VIDEO_HEIGHT))
                
            out.write(frame_image)
            
        out.release()
        logging.info(f"Successfully encoded video to temporary file: {output_path}")


    async def handler(
        self, keys: list[str], datums: AsyncIterable[Datum], md: Metadata
    ) -> Messages:

        key = keys[0] if len(keys) > 0 else "/example_video/video.mp4"

        async for datum in datums:
            index_bytes = datum.value[:4]
            frame_bytes = datum.value[4:]
            index = struct.unpack('<I', index_bytes)[0]

            logger.debug(f"Received frame index: {index} for key: {key}")

            frame = Frame(index=index, data=frame_bytes)
            self.add_frame(frame)

        output_video_path = f"/videos/{os.path.basename(key)}"

        self.build_video(output_video_path)

        metadata = {
            "video_path": output_video_path,
            "status": "Success",
            "mime_type": "video/mp4",
        }

        return Messages(Message(json.dumps(metadata).encode('utf-8'), keys=keys))


if __name__ == "__main__":
    grpc_server = ReduceAsyncServer(ReduceCounter)
    grpc_server.start()