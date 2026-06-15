"""
sound.py — Sound effects for hits, misses, and sunk ships.

Design
------
* No bundled audio files — short WAV clips are *synthesised* at
  startup using only the standard-library ``wave``, ``struct``, and
  ``math`` modules, then kept in memory.
* Playback is handled by ``pygame.mixer``, which works cross-platform
  (Windows, macOS, Linux) via SDL2's audio backends — this is the only
  third-party dependency the game has.
* If pygame isn't installed, or no audio device is available (e.g. a
  headless CI machine), playback becomes a safe no-op so the game
  still runs fine — only the sound is skipped.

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
import sys
import wave

try:
    import pygame
except ImportError:  # pragma: no cover - exercised when pygame is missing
    pygame = None  # type: ignore[assignment]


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
    """Generates and plays the game's sound effects via ``pygame.mixer``.

    All clips are synthesised once at construction time as in-memory
    WAV data and wrapped in ``pygame.mixer.Sound`` objects. Calling
    ``.play()`` on a ``Sound`` is non-blocking, so sound effects never
    freeze the UI.

    If pygame is missing, or ``pygame.mixer.init()`` fails (e.g. no
    audio device on a headless machine), every method becomes a no-op
    and ``self.enabled`` is ``False`` — the game keeps running silently.
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled and pygame is not None

        self._hit_sound: "pygame.mixer.Sound | None" = None
        self._miss_sound: "pygame.mixer.Sound | None" = None
        self._sunk_sound: "pygame.mixer.Sound | None" = None

        if not enabled:
            return

        if pygame is None:
            print(
                "sound.py: pygame is not installed — sound effects are "
                "disabled. Run 'pip install -r requirements.txt' to enable "
                "them.",
                file=sys.stderr,
            )
            return

        try:
            if not pygame.mixer.get_init():
                # Mono, matching the sample rate the WAV clips are
                # synthesised at, to avoid any on-the-fly resampling.
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1)
        except Exception as exc:  # pragma: no cover - depends on host audio
            print(f"sound.py: audio device unavailable, sound effects "
                  f"disabled ({exc})", file=sys.stderr)
            self.enabled = False
            return

        try:
            # pygame.mixer.Sound can load directly from an in-memory WAV
            # file (a seekable, file-like object) — SDL_mixer takes care
            # of resampling/converting to the mixer's actual format, so
            # this works regardless of how the mixer was initialised.
            self._hit_sound = pygame.mixer.Sound(file=io.BytesIO(_make_hit_sound()))
            self._miss_sound = pygame.mixer.Sound(file=io.BytesIO(_make_miss_sound()))
            self._sunk_sound = pygame.mixer.Sound(file=io.BytesIO(_make_sunk_sound()))
        except Exception as exc:  # pragma: no cover - defensive
            print(f"sound.py: failed to load sound effects, disabling "
                  f"({exc})", file=sys.stderr)
            self.enabled = False

    def _play(self, sound: "pygame.mixer.Sound | None") -> None:
        if not self.enabled or sound is None:
            return
        try:
            sound.play()
        except Exception:
            # Never let audio errors interrupt gameplay.
            pass

    def play_hit(self) -> None:
        """Play the 'hit' explosion sound."""
        self._play(self._hit_sound)

    def play_miss(self) -> None:
        """Play the 'miss' splash sound."""
        self._play(self._miss_sound)

    def play_sunk(self) -> None:
        """Play the deeper 'ship sunk' explosion sound."""
        self._play(self._sunk_sound)
