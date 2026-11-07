"""Stage 2: Adaptive Non-Destructive Computer Vision Preprocessor."""

from typing import Any

import pymupdf


def render_page_variants(
    page: pymupdf.Page, dpi: int = 300
) -> dict[str, tuple[bytes, dict[str, Any]]]:
    """Generate image variants non-destructively.

    Returns dict mapping variant_name -> (image_bytes_pnm, metadata).
    """
    variants = {}

    # Variant 1: Base Grayscale 300 DPI (Default cleanest representation)
    pix_gray = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    variants["raw_gray"] = (
        pix_gray.tobytes("pnm"),
        {"dpi": dpi, "colorspace": "gray", "width": pix_gray.width, "height": pix_gray.height},
    )

    # Variant 2: Contrast-Enhanced (Gamma adjustment for faded typewriter ink)
    pix_contrast = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    pix_contrast.gamma_with(0.85)  # Darkens text strokes slightly
    variants["contrast_enhanced"] = (
        pix_contrast.tobytes("pnm"),
        {"dpi": dpi, "colorspace": "gray", "gamma": 0.85},
    )

    # Variant 3: Conditional Color Stamp Analysis
    # Render in RGB to check for colored rubber ink (red, purple, blue)
    pix_rgb = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    samples = bytearray(pix_rgb.samples)
    colored_pixels = 0
    total_pixels = pix_rgb.width * pix_rgb.height

    # Fast sampling check (every 5th pixel)
    for i in range(0, len(samples), 3 * 5):
        r, g, b = samples[i], samples[i + 1], samples[i + 2]
        # Check for non-neutral ink saturation (colored stamps: red or blue/purple)
        if (r > 100 and r > g + 40 and r > b + 40) or (b > 100 and b > r + 30 and b > g + 30):
            colored_pixels += 1

    colored_ratio = (colored_pixels * 5) / max(total_pixels, 1)

    if colored_ratio > 0.005:
        # Colored stamp detected! Lighten colored stamp ink towards background
        for i in range(0, len(samples), 3):
            r, g, b = samples[i], samples[i + 1], samples[i + 2]
            if (r > 90 and r > g + 30 and r > b + 30) or (b > 90 and b > r + 25 and b > g + 25):
                # Suppress colored stamp pixel to white
                samples[i] = 255
                samples[i + 1] = 255
                samples[i + 2] = 255
        
        pix_desaturated = pymupdf.Pixmap(
            pymupdf.csRGB, pix_rgb.width, pix_rgb.height, samples, False
        )
        # Convert to gray for OCR
        pix_desat_gray = pymupdf.Pixmap(pymupdf.csGRAY, pix_desaturated)
        variants["stamp_suppressed"] = (
            pix_desat_gray.tobytes("pnm"),
            {"dpi": dpi, "stamp_detected": True, "colored_pixel_ratio": round(colored_ratio, 4)},
        )
    else:
        variants["stamp_suppressed"] = (
            pix_gray.tobytes("pnm"),
            {"dpi": dpi, "stamp_detected": False, "colored_pixel_ratio": round(colored_ratio, 4)},
        )

    return variants
