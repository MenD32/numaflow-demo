from pynumaflow.mapper import Messages, Message, Datum, MapServer
import logging
from ultralytics import YOLO # type: ignore
import tempfile
from PIL import Image
import io
import json
import base64
import struct

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def handler(keys: list[str], datum: Datum) -> Messages:
    """
    A handler that downloads a video, processes its frames, emits them as
    Numaflow Messages, and cleans up the temporary file.
    """

    logger.debug(f"Processing frame...")

    index_bytes = datum.value[:4]
    frame_bytes = datum.value[4:]

    frame_index = struct.unpack('<I', index_bytes)[0]

    logger.debug(f"Frame index: {frame_index}")

    messages = Messages()

    model = YOLO('/tmp/yolov8n.pt')
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=True) as temp_img_file:


        temp_img_file.write(frame_bytes)
        temp_img_file.flush()
        im1 = Image.open(temp_img_file.name)
        results = model.predict(source=im1, save=True)  # save plotted images
        for result in results:
            im_annotated_np = result.plot()
            class_names = [model.names[int(class_id)] for class_id in result.boxes.cls] # type: ignore
            im_annotated_rgb = Image.fromarray(im_annotated_np[..., ::-1]) # Reversing BGR to RGB
            image_bytes_out = io.BytesIO()
            im_annotated_rgb.save(image_bytes_out, format="JPEG")
            
            payload_bytes = index_bytes + image_bytes_out.getbuffer().tobytes()

            messages.append(
                Message(
                    payload_bytes,
                    tags=list(set(class_names)),
                    keys=keys,
                )
            )

    return messages


if __name__ == "__main__":
    # The main() function for local testing is removed since the script is now
    # structured as a Numaflow mapstreamer.

    grpc_server = MapServer(handler)
    grpc_server.start()