"""Local audio for animatics. No voice or music service is contacted."""
import base64
from io import BytesIO
from math import exp, pi, sin
from struct import pack
import wave


def _uri(payload, mime):
    return f"data:audio/{mime};base64," + base64.b64encode(payload).decode("ascii")


def local_track(path):
    mime = {".wav": "wav", ".mp3": "mpeg"}.get(path.suffix.lower())
    if not mime or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Use WAV or MP3 up to 32 MiB per track")
    return _uri(path.read_bytes(), mime)


def beacon_score():
    """Original 24-second bell study, rendered only for the lighthouse demo."""
    rate = 16000
    samples = [0.0] * (24 * rate)
    chords = [(0, (50, 57, 64, 69)), (6, (46, 53, 60, 65)),
              (11, (48, 55, 62, 67)), (17, (50, 57, 66, 69))]
    for start, notes in chords:
        for j, note in enumerate(notes):
            offset = int((start + j * 0.52) * rate)
            hz = 440 * 2 ** ((note - 69) / 12)
            for i in range(min(rate * 7, len(samples) - offset)):
                t = i / rate
                x = 2 * pi * hz * t
                env = min(1, t * 9, (7 - t) * 2) * exp(-0.67 * t)
                samples[offset+i] += env * (sin(x) + 0.17 * sin(2.003 * x))
    stream = BytesIO()
    with wave.open(stream, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "NONE"))
        w.writeframes(b"".join(pack("<h", int(5200 * x * min(1, (len(samples)-i)/rate)))
                               for i, x in enumerate(samples)))
    return _uri(stream.getvalue(), "wav")
