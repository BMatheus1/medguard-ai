"""Generate a three-second pose example from the public MediaPipe fixture."""
import argparse
from pathlib import Path

import av
import cv2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    image = cv2.imread(str(args.image))
    if image is None:
        parser.error("Não foi possível ler a imagem de referência.")
    height, width = image.shape[:2]
    image = image[: height - height % 2, : width - width % 2]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(args.output), "w", format="mp4") as container:
        stream = container.add_stream("libx264", rate=16)
        stream.width = image.shape[1]
        stream.height = image.shape[0]
        stream.pix_fmt = "yuv420p"
        for _ in range(48):
            frame = av.VideoFrame.from_ndarray(image, format="bgr24")
            container.mux(stream.encode(frame))
        container.mux(stream.encode(None))


if __name__ == "__main__":
    main()
