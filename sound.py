"""
sound.py — Lightweight, cross-platform sound effects for hits and misses.

Design goals
------------
* Zero third-party dependencies (keeps the PyInstaller build simple —
  no extra ``--add-data`` for audio assets).
* No bundled audio files — short WAV clips are *synthesised* at startup
  using only the standard-library ``wave``, ``struct``, and ``math``
  modules, then kept in memory.
* Works cross-platform:
    - Windows: played via the standard-library ``winsound`` module,
      straight from memory (``SND_MEMORY | SND_ASYNC``, no temp files).
    - macOS: played via the built-in ``afplay`` command-line tool.
    - Linux: played via whichever of ``paplay``, ``aplay``, ``play``
      (SoX), or ``ffplay`` is available on the system.
  On macOS/Linux the synthesised clips are written once to small
  temporary WAV files (external players need a file path), then played
  back asynchronously so the game never blocks while a sound plays.
* If no usable playback method can be found, playback becomes a safe
  no-op so the game still runs fine — only the sound is skipped.

Usage
-----
    from sound import SoundPlayer

    sounds = SoundPlayer()
    sounds.play_hit()
    sounds.play_miss()
    sounds.play_sunk()
"""

from __future__ import annotations

import atexit
import io
import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave

# Import winsound at module level (not inside a function) so PyInstaller's
# dependency analyzer detects and bundles it into the .exe. winsound only
# exists on Windows, so this is wrapped in a try/except — on other
# platforms ``winsound`` stays ``None`` and the POSIX playback path
# (see below) is used instead.
try:
    import winsound
except ImportError:  # pragma: no cover - only triggers on non-Windows
    winsound = None  # type: ignore[assignment]


SAMPLE_RATE = 22_050   # Hz — plenty for short, simple effects

# Command-line audio players to try on macOS / Linux, in order of
# preference. Each entry is (executable name, extra CLI args) needed to
# play a WAV file without printing anything to the terminal. All of
# these exit on their own once playback finishes, and are launched
# asynchronously so the game never blocks.
_POSIX_PLAYERS: list[tuple[str, list[str]]] = [
    ("afplay", []),                                              # macOS
    ("paplay", []),                                              # Linux / PulseAudio / PipeWire
    ("aplay", ["-q"]),                                           # Linux / ALSA
    ("play", ["-q"]),                                            # Linux / SoX
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),  # last resort
]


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


def _find_posix_player() -> list[str] | None:
    """Return the argv prefix for the first available command-line audio
    player on macOS/Linux, or ``None`` if none of the candidates exist."""
    for exe, extra_args in _POSIX_PLAYERS:
        path = shutil.which(exe)
        if path:
            return [path, *extra_args]
    return None


class SoundPlayer:
    """Generates and plays the game's sound effects.

    All clips are synthesised once at construction time and kept as raw
    WAV bytes in memory.

    Playback strategy:
      * Windows — ``winsound.PlaySound`` with ``SND_MEMORY | SND_ASYNC``,
        played directly from the in-memory bytes.
      * macOS/Linux — the WAV bytes are written once to small temporary
        files, then played asynchronously via an available
        command-line player (``afplay``, ``paplay``, ``aplay``, ``play``,
        or ``ffplay``).
      * If neither is possible, playback is a no-op so the game still
        runs fine — only the sound is skipped.
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

        self._hit_wav: bytes = b""
        self._miss_wav: bytes = b""
        self._sunk_wav: bytes = b""

        # Used only on macOS/Linux (paths to temp WAV files).
        self._hit_path: str | None = None
        self._miss_path: str | None = None
        self._sunk_path: str | None = None
        self._posix_player: list[str] | None = None
        self._temp_dir: str | None = None

        # Keep a reference to whichever buffer is currently playing on
        # Windows. SND_ASYNC | SND_MEMORY plays from this buffer in the
        # background; if Python garbage-collects the bytes object while
        # it's still playing, Windows can fail silently or play garbage.
        # Holding a reference here keeps the buffer alive for the
        # duration.
        self._now_playing: bytes = b""

        if not self.enabled:
            return

        try:
            self._hit_wav = _make_hit_sound()
            self._miss_wav = _make_miss_sound()
            self._sunk_wav = _make_sunk_sound()
        except Exception:
            # If anything goes wrong generating audio, disable sound
            # rather than crash the game.
            self.enabled = False
            return

        if winsound is not None:
            # Windows: nothing further to set up — playback reads
            # straight from the in-memory WAV bytes.
            return

        # macOS/Linux: find a player and write the clips to temp files.
        self._posix_player = _find_posix_player()
        if self._posix_player is None:
            # No known audio player on this system — disable gracefully.
            self.enabled = False
            return

        try:
            self._temp_dir = tempfile.mkdtemp(prefix="morskyi_biy_sfx_")
            self._hit_path = self._write_temp_wav("hit", self._hit_wav)
            self._miss_path = self._write_temp_wav("miss", self._miss_wav)
            self._sunk_path = self._write_temp_wav("sunk", self._sunk_wav)
            atexit.register(self._cleanup_temp_files)
        except Exception:
            self.enabled = False

    def _write_temp_wav(self, label: str, wav_bytes: bytes) -> str:
        """Write *wav_bytes* to ``<temp_dir>/<label>.wav`` and return its
        path."""
        assert self._temp_dir is not None
        path = os.path.join(self._temp_dir, f"{label}.wav")
        with open(path, "wb") as f:
            f.write(wav_bytes)
        return path

    def _cleanup_temp_files(self) -> None:
        if self._temp_dir and os.path.isdir(self._temp_dir):
            shutil.rmtree(self._temp_dir, ignore_errors=True)

    def _play(self, wav_bytes: bytes, path: str | None) -> None:
        if not self.enabled:
            return
        try:
            if winsound is not None:
                if not wav_bytes:
                    return
                self._now_playing = wav_bytes
                winsound.PlaySound(
                    self._now_playing,
                    winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
            elif self._posix_player and path:
                subprocess.Popen(
                    [*self._posix_player, path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception:
            # Never let audio errors interrupt gameplay.
            pass

    def play_hit(self) -> None:
        """Play the 'hit' explosion sound."""
        self._play(self._hit_wav, self._hit_path)

    def play_miss(self) -> None:
        """Play the 'miss' splash sound."""
        self._play(self._miss_wav, self._miss_path)

    def play_sunk(self) -> None:
        """Play the deeper 'ship sunk' explosion sound."""
        self._play(self._sunk_wav, self._sunk_path)
