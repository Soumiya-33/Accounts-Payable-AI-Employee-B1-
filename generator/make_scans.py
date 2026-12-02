"""Convert clean digital PDFs into slightly rotated, noisy image-based scan PDFs."""

from __future__ import annotations

import io
from pathlib import Path
import random

import pymupdf
from PIL import Image, ImageFilter

from generator.config import DEFAULT_SEED


def _add_light_noise(img: Image.Image, rng: random.Random, ratio: float = 0.004) -> Image.Image:
    """Add subtle salt-and-pepper grain to simulate a scanned page while preserving legibility."""
    noisy = img.copy()
    pixels = noisy.load()
    width, height = noisy.size
    num_dots = int(width * height * ratio)
    for _ in range(num_dots):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        shade = rng.choice((215, 225, 235, 190))
        pixels[x, y] = (shade, shade, shade)
    return noisy


def convert_pdf_to_scan(
    pdf_path: Path,
    *,
    dpi: int = 150,
    angle: float = 1.4,
    blur_radius: float = 0.35,
    seed: int = DEFAULT_SEED,
) -> Path:
    """Rasterize each page of a PDF, apply slight rotation/blur/noise, and overwrite as image PDF.

    Args:
        pdf_path: Target PDF file to convert in-place into an image-only scan PDF.
        dpi: Rendering resolution in dots per inch (default 150 DPI per spec).
        angle: Rotation angle in degrees (1-2 degrees recommended).
        blur_radius: Gentle Gaussian blur radius.
        seed: Deterministic seed for noise pattern.

    Returns:
        Path to the resulting scanned PDF.
    """
    rng = random.Random(seed)
    source_bytes = pdf_path.read_bytes()
    src_doc = pymupdf.open(stream=source_bytes, filetype="pdf")
    out_doc = pymupdf.open()

    try:
        for page in src_doc:
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            rotated = img.rotate(
                angle,
                resample=Image.Resampling.BICUBIC,
                expand=False,
                fillcolor=(255, 255, 255),
            )
            if blur_radius > 0:
                rotated = rotated.filter(ImageFilter.GaussianBlur(radius=blur_radius))
            noisy = _add_light_noise(rotated, rng=rng)

            img_buf = io.BytesIO()
            noisy.save(img_buf, format="PNG")
            img_bytes = img_buf.getvalue()

            out_page = out_doc.new_page(width=page.rect.width, height=page.rect.height)
            out_page.insert_image(out_page.rect, stream=img_bytes)

        temp_path = pdf_path.with_suffix(".scan_tmp.pdf")
        out_doc.save(str(temp_path))
    finally:
        out_doc.close()
        src_doc.close()

    temp_path.replace(pdf_path)
    return pdf_path


def make_scans(pdf_paths: list[Path], seed: int = DEFAULT_SEED) -> list[Path]:
    """Convert a list of invoice PDFs into deterministic scanned PDFs."""
    angles = (1.2, -1.5, 1.8, -1.1)
    converted: list[Path] = []
    for idx, path in enumerate(pdf_paths):
        angle = angles[idx % len(angles)]
        converted.append(
            convert_pdf_to_scan(path, dpi=150, angle=angle, blur_radius=0.35, seed=seed + idx)
        )
    return converted
