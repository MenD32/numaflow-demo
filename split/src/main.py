import cv2
import asyncio
import os
import tempfile
import requests
import logging
from typing import AsyncIterable
from pynumaflow.mapstreamer import Message, Datum, MapStreamAsyncServer, MapStreamer
import struct

VIDEO_CAPS = {}

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
FRAME_COUNTS = {}
TEMP_FILE_PATHS = {}

FRAME_SKIP_INTERVAL = int(os.getenv("FRAME_SKIP_INTERVAL", "100"))

class VideoSplitterStream(MapStreamer):
    """
    Implements the MapStreamer to download a video from a URL and stream its frames.
    """
    async def handler(self, keys: list[str], datum: Datum) -> AsyncIterable[Message]:
        video_url = datum.value.decode("utf-8").strip()
        key = video_url

        logger.debug(f"Processing URL for key {key}: {video_url}")
            
        if key not in VIDEO_CAPS:
            
            temp_file_obj = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
            temp_file = temp_file_obj.name
            temp_file_obj.close()
            
            try:
                logger.debug(f"Starting download to {temp_file}...")
                response = requests.get(video_url, stream=True, timeout=300) # 5-min timeout
                response.raise_for_status()

                with open(temp_file, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                TEMP_FILE_PATHS[key] = temp_file # Store the unique path

            except requests.exceptions.RequestException as e:
                logger.error(f"Download failed for {video_url}: {e}")
                if os.path.exists(temp_file): os.unlink(temp_file)
                yield Message.to_drop()
                return
            
            except Exception as e:
                logger.error(f"An unexpected error occurred during setup: {e}")
                if os.path.exists(temp_file): os.unlink(temp_file)
                yield Message.to_drop()
                return

            VIDEO_CAPS[key] = cv2.VideoCapture(temp_file)
            FRAME_COUNTS[key] = 0
            
            if not VIDEO_CAPS[key].isOpened():
                logger.error(f"Failed to open video for key: {key} at {temp_file}. Check dependencies.")
                del VIDEO_CAPS[key]
                os.unlink(TEMP_FILE_PATHS.pop(key))
                yield Message.to_drop()
                return

        # --- STREAMING: Read and Yield Frames ---
        cap = VIDEO_CAPS[key]
        frame_count = FRAME_COUNTS[key]

        while True:
            
            await asyncio.sleep(0)
            
            ret, frame = cap.read()
            frame_count += 1
            if frame_count % FRAME_SKIP_INTERVAL != 0:
                continue
            
            if not ret:
                logger.warning(f"End of video or read error for key: {key}")
                
                cap.release()
                del VIDEO_CAPS[key]
                unique_path = TEMP_FILE_PATHS.pop(key, None)
                if unique_path and os.path.exists(unique_path):
                    os.unlink(unique_path)
                
                yield Message.to_drop()
                break

            FRAME_COUNTS[key] = frame_count

            is_success, buffer = cv2.imencode(".jpg", frame)

            index_bytes = struct.pack('<I', frame_count)

            combined_payload = index_bytes + buffer.tobytes()

            if is_success:
                logger.debug(f"Successfully encoded frame {frame_count} for key: {key}")
                yield Message(
                    combined_payload,
                    keys=[video_url]
                )


if __name__ == "__main__":
    handler = VideoSplitterStream()
    grpc_server = MapStreamAsyncServer(handler)
    grpc_server.start()