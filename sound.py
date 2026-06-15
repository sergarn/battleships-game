"""
sound.py — Lightweight sound effects for hits and misses.

Design goals
------------
* Zero third-party dependencies (keeps the PyInstaller build simple —
  no extra ``--add-data`` for audio assets).
* No bundled audio files — short WAV clips are *synthesised* at startup
  using only the standard-library ``wave``, ``struct``, and ``math``
  modules, then kept in memory.
* Works on Windows via ``winsound`` (built into the Python standard
  library on Windows). On other platforms, playback is a safe no-op so
  the game still runs fine during development on macOS/Linux — only the
  sound is skipped.

Usage
-----
    from sound import SoundPlayer

    sounds = SoundPlayer()
    sounds.play_hit()
    sounds.play_miss()
    sounds.play_sunk()
"""

from __future__ import annotations

import io
import math
import struct
import wave

# Import winsound at module level (not inside a function) so PyInstaller's
# dependency analyzer detects and bundles it into the .exe. winsound only
# exists on Windows, so this is wrapped in a try/except — on other
# platforms ``winsound`` stays ``None`` and playback becomes a no-op.
try:
    import winsound
except ImportError:  # pragma: no cover - only triggers on non-Windows
    winsound = None  # type: ignore[assignment]


SAMPLE_RATE = 22_050   # Hz — plenty for short, simple effects


def _tone(freq: float, duration: float, volume: float = 0.5,
          decay: bool = True) -> list[int]:
    """Generate a list of 16-bit PCM samples for a sine tone.

    If *decay* is True, the tone fades out exponentially (gives a more
    natural "blip"/"thud" feel instead of an abrupt cutoff).
    """
    n_samples = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-6 * t / duration) if decay else 1.0
        value = math.sin(2 * math.pi * freq * t) * volume * env
        samples.append(int(max(-1.0, min(1.0, value)) * 32767))
    return samples


def _noise_burst(duration: float, volume: float = 0.5) -> list[int]:
    """Generate a short burst of pseudo-random noise that decays quickly —
    used for the "explosion" hit sound."""
    import random
    n_samples = int(SAMPLE_RATE * duration)
    rng = random.Random(12345)  # fixed seed -> identical sound every run
    samples = []
    for i in range(n_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-8 * t / duration)
        value = (rng.uniform(-1.0, 1.0)) * volume * env
        samples.append(int(max(-1.0, min(1.0, value)) * 32767))
    return samples


def _mix(*sample_lists: list[int]) -> list[int]:
    """Mix multiple sample lists together (shorter lists are zero-padded)."""
    length = max(len(s) for s in sample_lists)
    out = [0] * length
    for samples in sample_lists:
        for i, v in enumerate(samples):
            out[i] += v
    # Clip to valid 16-bit range after mixing.
    return [max(-32768, min(32767, v)) for v in out]


def _samples_to_wav_bytes(samples: list[int]) -> bytes:
    """Pack 16-bit mono PCM samples into an in-memory WAV file."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = struct.pack("<" + "h" * len(samples), *samples)
        wf.writeframes(frames)
    return buf.getvalue()


def _make_hit_sound() -> bytes:
    """A short, punchy 'explosion' — low rumble + noise burst."""
    rumble = _tone(110, 0.30, volume=0.6)
    noise = _noise_burst(0.22, volume=0.7)
    return _samples_to_wav_bytes(_mix(rumble, noise))


def _make_miss_sound() -> bytes:
    """A light 'splash' — a quick descending blip."""
    # Two short tones in quick succession give a "plip-plop" splash feel.
    part1 = _tone(900, 0.07, volume=0.4)
    part2 = _tone(500, 0.10, volume=0.35)
    samples = part1 + part2
    return _samples_to_wav_bytes(samples)


def _make_sunk_sound() -> bytes:
    """A deeper, longer explosion for when a ship is fully sunk."""
    rumble = _tone(80, 0.55, volume=0.7)
    noise = _noise_burst(0.45, volume=0.8)
    return _samples_to_wav_bytes(_mix(rumble, noise))


class SoundPlayer:
    """Generates and plays the game's sound effects.

    All clips are synthesised once at construction time and kept as raw
    WAV bytes in memory. Playback uses ``winsound`` on Windows
    (``SND_MEMORY | SND_ASYNC`` — non-blocking, no temp files). On
    non-Windows platforms, playback methods are no-ops.
    """

    def __init__(self, enabled: bool = True) -> None:
        # Sound is only possible if winsound imported successfully above.
        self.enabled = enabled and winsound is not None

        self._hit_wav: bytes = b""
        self._miss_wav: bytes = b""
        self._sunk_wav: bytes = b""

        # Keep a reference to whichever buffer is currently playing.
        # SND_ASYNC | SND_MEMORY plays from this buffer in the background;
        # if Python garbage-collects the bytes object while it's still
        # playing, Windows can fail silently or play garbage. Holding a
        # reference here keeps the buffer alive for the duration.
        self._now_playing: bytes = b""

        if self.enabled:
            try:
                self._hit_wav = _make_hit_sound()
                self._miss_wav = _make_miss_sound()
                self._sunk_wav = _make_sunk_sound()
            except Exception:
                # If anything goes wrong generating audio, disable sound
                # rather than crash the game.
                self.enabled = False

    def _play(self, wav_bytes: bytes) -> None:
        if not self.enabled or not wav_bytes or winsound is None:
            return
        try:
            self._now_playing = wav_bytes
            winsound.PlaySound(
                self._now_playing,
                winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except Exception:
            # Never let audio errors interrupt gameplay.
            pass

    def play_hit(self) -> None:
        """Play the 'hit' explosion sound."""
        self._play(self._hit_wav)

    def play_miss(self) -> None:
        """Play the 'miss' splash sound."""
        self._play(self._miss_wav)

    def play_sunk(self) -> None:
        """Play the deeper 'ship sunk' explosion sound."""
        self._play(self._sunk_wav)
