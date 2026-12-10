"""Generate two three-choice Huggins pitch trials (Milne et al., 2021)."""
from pathlib import Path
import wave

import numpy as np


def main():
    rate = 44100
    rng = np.random.default_rng(20261210)
    dest = Path(__file__).parent / '_static' / 'stimuli' / 'headphone-screen'
    dest.mkdir(parents=True, exist_ok=True)
    frequencies = np.fft.rfftfreq(rate, 1 / rate)
    band = (frequencies >= 564) & (frequencies <= 636)
    ramp = (1 - np.cos(np.linspace(0, np.pi, round(.02 * rate)))) / 2
    for clip in range(1, 7):
        left = rng.normal(size=rate)
        spectrum = np.fft.rfft(left)
        if clip in (2, 5):
            spectrum[band] *= -1
        right = np.fft.irfft(spectrum, n=rate)
        stereo = np.column_stack((left, right))
        stereo *= .025 / np.sqrt(np.mean(stereo**2))
        stereo[:len(ramp)] *= ramp[:, None]
        stereo[-len(ramp):] *= ramp[::-1, None]
        assert np.max(np.abs(stereo)) < 1
        with wave.open(str(dest / f'pitch-{clip}.wav'), 'wb') as audio:
            audio.setparams((2, 2, rate, 0, 'NONE', 'not compressed'))
            audio.writeframes(np.rint(stereo * 32767).astype('<i2').tobytes())


if __name__ == '__main__':
    main()
