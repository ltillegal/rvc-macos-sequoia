"""Small helpers for audio data that crosses the RVC <-> file boundary.

``infer.modules.vc.pipeline.pipeline`` returns **int16** samples scaled to the
full 16-bit range (its peak is about ``0.99 * 32768``).  Gradio's audio player
normalises such an array by itself, so playback in the browser sounds right.
``soundfile.write`` does not: it expects float samples in ``[-1, 1]`` and clips
everything above ``1.0`` when it writes PCM16.  An int16 array handed to it
unchanged therefore becomes a brick-walled, heavily distorted file - audible
only after downloading the WAV, while the browser preview still plays the
in-memory array and sounds fine.

Always convert pipeline output with :func:`to_float32` before concatenating or
writing it.
"""


def to_float32(audio):
    """Return *audio* as float32 samples in ``[-1, 1]``.

    int16 is what the RVC pipeline produces; int32 is accepted for symmetry so
    a future pipeline change cannot reintroduce the same clipping bug.

    numpy is imported lazily: the cheap CI checks import this module without
    installing numpy.
    """
    import numpy as np

    data = np.asarray(audio)
    if data.dtype == np.int16:
        return data.astype(np.float32) / 32768.0
    if data.dtype == np.int32:
        return data.astype(np.float32) / 2147483648.0
    return data.astype(np.float32)
