"""Stage 3 - Image of PE Metadata (IPM), exactly as in MCPDS.

Each byte value is a Markov state. The transition counts between consecutive
bytes of the PE metadata are row-normalised into probabilities and scaled by
255, giving a 256 x 256 grayscale image.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

# Display ramp: paper -> graphite -> ink (tokens --color-paper, --ent-5, --color-ink)
_RAMP = np.array([[0xF1, 0xF2, 0xF4], [0x7A, 0x82, 0x90], [0x16, 0x18, 0x1D]], dtype=np.float32)


def markov_matrix(byte_seq: bytes) -> np.ndarray:
    """Row-normalised 256x256 transition-probability matrix (float32, 0-1)."""
    a = np.frombuffer(byte_seq, dtype=np.uint8)
    counts = np.zeros((256, 256), dtype=np.float64)
    if a.size >= 2:
        np.add.at(counts, (a[:-1], a[1:]), 1.0)
    rows = counts.sum(axis=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        probs = np.where(rows > 0, counts / rows, 0.0)
    return probs.astype(np.float32)


def generate_ipm(metadata_bytes: bytes) -> np.ndarray:
    """IPM as uint8 256x256 (pixel = 255 * transition probability)."""
    return np.rint(markov_matrix(metadata_bytes) * 255.0).astype(np.uint8)


def colourise(gray: np.ndarray, boost: bool = True) -> np.ndarray:
    """Map a 0-255 image onto the PackGuard ramp for display.

    IPMs are sparse (most pixels 0), so a square-root boost makes the
    few visible transitions readable without changing their order.
    """
    x = gray.astype(np.float32) / 255.0
    if boost:
        x = np.sqrt(x)
    lo = np.clip(x * 2, 0, 1)[..., None]
    hi = np.clip(x * 2 - 1, 0, 1)[..., None]
    rgb = np.where(x[..., None] <= 0.5,
                   _RAMP[0] + (_RAMP[1] - _RAMP[0]) * lo,
                   _RAMP[1] + (_RAMP[2] - _RAMP[1]) * hi)
    return rgb.astype(np.uint8)


def enlarge_dots(gray: np.ndarray, radius: int = 1) -> np.ndarray:
    """Display only: grow every non-zero cell to a (2r+1)^2 block so sparse IPMs are visible.
    The model always receives the exact 256x256 IPM, never this copy."""
    out = gray.copy()
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            out = np.maximum(out, np.roll(np.roll(gray, dy, axis=0), dx, axis=1))
    return out


def save_ipm_png(ipm: np.ndarray, path: str, scale: int = 2, enlarge: bool = True) -> None:
    img = Image.fromarray(colourise(enlarge_dots(ipm) if enlarge else ipm))
    if scale > 1:
        img = img.resize((256 * scale, 256 * scale), Image.NEAREST)
    img.save(path)
