import math
import os
import time
import wave
from pathlib import Path

import av
import numpy as np

from app.core.config import MAX_UPLOAD_BYTES
from app.services.audio.config import AudioError
from app.services.audio.contract import AcousticFeatures, Energy, Span
from app.services.contracts import MediaInput
from app.services.uploads import media_header

RATE = 16000
MAX_SECONDS = 300
WINDOW = RATE // 10
FORMATS = {
    "audio/wav": (".wav", "wav"),
    "audio/mpeg": (".mp3", "mp3"),
    "audio/mp4": (".m4a", "mov"),
}


def dbfs(power: float) -> float:
    return round(10 * math.log10(max(1e-12, power)), 1)


def decode(media: MediaInput, target: Path) -> AcousticFeatures:
    invalid = "Áudio inválido, incompatível ou fora dos limites de processamento."
    frames = []
    count = 0
    original_count = 0
    deadline = time.monotonic() + 45
    try:
        suffix, demuxer = FORMATS[media.mime]
        with media.path.open("rb") as source:
            if os.fstat(source.fileno()).st_size > MAX_UPLOAD_BYTES or not media_header(
                suffix, source.read(4096)
            ):
                raise AudioError(invalid)
            source.seek(0)
            options = {"protocol_whitelist": "file", "enable_drefs": "0", "err_detect": "explode"}
            with av.open(source, format=demuxer, options=options) as container:
                if len(container.streams.audio) != 1 or container.streams.video:
                    raise AudioError(invalid)
                stream = container.streams.audio[0]
                rate, channels = stream.rate, stream.channels
                if not 8000 <= rate <= 192000 or not 1 <= channels <= 8:
                    raise AudioError(invalid)
                if (
                    container.duration is not None
                    and container.duration / av.time_base > MAX_SECONDS + 0.1
                ):
                    raise AudioError(invalid)
                resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
                with wave.open(str(target), "wb") as wav:
                    wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))

                    def append(converted):
                        nonlocal count
                        samples = converted.to_ndarray().reshape(-1)
                        count += len(samples)
                        if count > RATE * MAX_SECONDS:
                            raise AudioError(invalid)
                        wav.writeframesraw(samples.astype("<i2", copy=False).tobytes())
                        frames.append(samples)

                    for frame in container.decode(stream):
                        if (
                            time.monotonic() > deadline
                            or frame.is_corrupt
                            or frame.sample_rate != rate
                        ):
                            raise AudioError(invalid)
                        original_count += frame.samples
                        for converted in resampler.resample(frame):
                            append(converted)
                    for converted in resampler.resample(None):
                        append(converted)
                expected = (
                    float(stream.duration * stream.time_base)
                    if stream.duration and stream.time_base
                    else 0
                )
                if not count or (
                    demuxer in ("wav", "mov") and expected - original_count / rate > 0.25
                ):
                    raise AudioError(invalid)
    except (av.error.FFmpegError, OSError, KeyError, ValueError) as error:
        raise AudioError(invalid) from error

    samples = np.concatenate(frames).astype(np.float32) / 32768
    powers = np.square(samples)
    energy = [
        Energy(start=i / RATE, dbfs=dbfs(float(powers[i : i + RATE].mean())))
        for i in range(0, count, RATE)
    ]
    silence = []
    start = None
    for i in range(0, count, WINDOW):
        quiet = dbfs(float(powers[i : i + WINDOW].mean())) <= -45
        if quiet and start is None:
            start = i / RATE
        if not quiet and start is not None:
            if i / RATE - start >= 0.299:
                silence.append(Span(start=start, end=i / RATE))
            start = None
    duration = count / RATE
    if start is not None and duration - start >= 0.299:
        silence.append(Span(start=start, end=duration))
    if not any(dbfs(float(powers[i : i + WINDOW].mean())) > -45 for i in range(0, count, WINDOW)):
        raise AudioError("Gravação silenciosa ou abaixo do limiar de energia de −45 dBFS.")
    return AcousticFeatures(
        duration=duration,
        sample_rate=rate,
        channels=channels,
        rms_dbfs=dbfs(float(powers.mean())),
        energy=energy,
        silence=silence,
    )
