"""Document Quality Assessment (DQA) and Adaptive Preprocessing for GovDoc-BN.

Evaluates document image quality (blur, noise, skew, low contrast, resolution)
and dynamically selects optimal preprocessing strategies while preserving raw
evidence and audit metadata.
"""

from dataclasses import asdict, dataclass
from typing import Any

import pymupdf


@dataclass
class QualityAssessmentResult:
    width: int
    height: int
    estimated_dpi: int
    is_insufficient_resolution: bool
    blur_score: float
    is_blurry: bool
    contrast_score: float
    is_low_contrast: bool
    p1: int
    p5: int
    p95: int
    p99: int
    noise_score: float
    is_noisy: bool
    skew_angle: float
    has_skew: bool
    illumination_variance: float
    has_uneven_illumination: bool
    recommended_strategy: str  # "standard", "contrast_boost", "despeckle", "rescale"
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _get_grayscale_pixmap(
    image_input: bytes | pymupdf.Pixmap | pymupdf.Page, dpi: int = 300
) -> pymupdf.Pixmap | None:
    """Normalize input into a DeviceGray Pixmap; returns None if input cannot be decoded."""
    try:
        if isinstance(image_input, pymupdf.Page):
            return image_input.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
        if isinstance(image_input, pymupdf.Pixmap):
            if image_input.colorspace == pymupdf.csGRAY and not image_input.alpha:
                return image_input
            return pymupdf.Pixmap(pymupdf.csGRAY, image_input)
        if isinstance(image_input, (bytes, bytearray)):
            pix = pymupdf.Pixmap(image_input)
            if pix.colorspace == pymupdf.csGRAY and not pix.alpha:
                return pix
            return pymupdf.Pixmap(pymupdf.csGRAY, pix)
    except Exception:
        return None
    return None


def assess_image_quality(
    image_input: bytes | pymupdf.Pixmap | pymupdf.Page,
    dpi: int = 300,
) -> QualityAssessmentResult | None:
    """Assess image quality across resolution, blur, contrast, noise, skew, and illumination."""
    pix = _get_grayscale_pixmap(image_input, dpi=dpi)
    if pix is None:
        return None
    width, height = pix.width, pix.height
    samples = pix.samples
    total_pixels = len(samples)

    if total_pixels == 0:
        return None

    # 1. Resolution & DPI estimation
    # Standard A4 is 8.27 x 11.69 inches.
    estimated_dpi = round(max(width / 8.27, height / 11.69))
    # For small cropped regions, check absolute pixel dimensions
    is_insufficient_resolution = (
        (width < 1000 and height < 1200 and estimated_dpi < 150)
        if (width > 600 or height > 600)
        else (width < 200 or height < 50)
    )

    # 2. Intensity Histogram & Percentiles
    hist = [0] * 256
    step = 2 if total_pixels > 500_000 else 1
    sampled_count = 0
    for i in range(0, total_pixels, step):
        hist[samples[i]] += 1
        sampled_count += 1

    cumsum = 0
    p1 = 0
    p5 = 0
    p95 = 255
    p99 = 255
    for val, count in enumerate(hist):
        cumsum += count
        if cumsum >= 0.01 * sampled_count and p1 == 0:
            p1 = val
        if cumsum >= 0.05 * sampled_count and p5 == 0:
            p5 = val
        if cumsum >= 0.95 * sampled_count and p95 == 255:
            p95 = val
        if cumsum >= 0.99 * sampled_count and p99 == 255:
            p99 = val
            break

    contrast_score = round((p95 - p5) / 255.0, 4)
    # Low contrast if dynamic range is narrow OR if darkest ink is washed out gray
    is_low_contrast = (contrast_score < 0.45) or (p1 >= 70)

    # 3. Blur Detection via Discrete Laplacian Variance on sampled grid
    w_step = max(1, width // 150)
    h_step = max(1, height // 150)
    lap_sum = 0
    lap_sq_sum = 0
    n_lap = 0
    for y in range(h_step, height - h_step, h_step):
        row = y * width
        row_up = (y - 1) * width
        row_dn = (y + 1) * width
        for x in range(w_step, width - w_step, w_step):
            val = int(samples[row + x])
            lap = (
                int(samples[row + x + 1])
                + int(samples[row + x - 1])
                + int(samples[row_dn + x])
                + int(samples[row_up + x])
                - 4 * val
            )
            lap_sum += lap
            lap_sq_sum += lap * lap
            n_lap += 1

    mean_lap = lap_sum / n_lap if n_lap else 0
    blur_score = round((lap_sq_sum / n_lap) - (mean_lap**2), 2) if n_lap else 0.0
    # Text images with sharp edges typically exhibit Laplacian variance > 1500
    is_blurry = blur_score < 1200.0

    # 4. Background Noise Assessment
    # High-frequency variance in background pixels (values >= p90)
    bg_sum = 0
    bg_sq_sum = 0
    bg_count = 0
    p90 = p95  # approximate background threshold
    for i in range(0, total_pixels, step * 2):
        val = samples[i]
        if val >= p90:
            bg_sum += val
            bg_sq_sum += val * val
            bg_count += 1
    if bg_count > 0:
        bg_mean = bg_sum / bg_count
        bg_var = (bg_sq_sum / bg_count) - (bg_mean**2)
        noise_score = round(bg_var**0.5, 2)
    else:
        noise_score = 0.0
    is_noisy = noise_score > 18.0

    # 5. Illumination Uniformity (4x4 block background variance)
    n_blocks_x = 4
    n_blocks_y = 4
    bx_w = max(1, width // n_blocks_x)
    by_h = max(1, height // n_blocks_y)
    block_bgs = []

    for by in range(n_blocks_y):
        for bx in range(n_blocks_x):
            x_start = bx * bx_w
            y_start = by * by_h
            b_hist = [0] * 256
            b_total = 0
            for y in range(y_start, min(height, y_start + by_h), 4):
                r_off = y * width
                for x in range(x_start, min(width, x_start + bx_w), 4):
                    b_hist[samples[r_off + x]] += 1
                    b_total += 1
            if b_total > 0:
                b_cum = 0
                for v in range(255, -1, -1):
                    b_cum += b_hist[v]
                    if b_cum >= 0.10 * b_total:
                        block_bgs.append(v)
                        break

    if block_bgs:
        illum_var = float(max(block_bgs) - min(block_bgs))
    else:
        illum_var = 0.0
    illumination_variance = round(illum_var, 2)
    has_uneven_illumination = illumination_variance > 50.0

    # 6. Skew Detection (Radon horizontal projection profile test across [-3 deg, +3 deg])
    # For speed, sample 50 equidistant rows in central 80% region
    best_var = -1.0
    best_angle = 0.0
    # Evaluate angles: -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0 degrees
    y_min = int(height * 0.1)
    y_max = int(height * 0.9)
    y_sample_step = max(1, (y_max - y_min) // 60)

    for deg in (-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0):
        # approximate slope tan(rad)
        rad = deg * 3.141592653589793 / 180.0
        tan_rad = rad  # small angle approximation
        row_sums = []
        for y in range(y_min, y_max, y_sample_step):
            r_sum = 0
            count = 0
            for x in range(0, width, max(1, width // 100)):
                y_offset = int(y + (x - width // 2) * tan_rad)
                if 0 <= y_offset < height:
                    r_sum += samples[y_offset * width + x]
                    count += 1
            if count > 0:
                row_sums.append(r_sum / count)
        if row_sums:
            mean_r = sum(row_sums) / len(row_sums)
            var_r = sum((r - mean_r) ** 2 for r in row_sums) / len(row_sums)
            if var_r > best_var:
                best_var = var_r
                best_angle = deg

    skew_angle = round(best_angle, 2)
    has_skew = abs(skew_angle) >= 1.0

    # 7. Select recommended strategy based on identified artifacts
    if is_low_contrast or p1 >= 70:
        recommended_strategy = "contrast_boost"
    elif is_insufficient_resolution:
        recommended_strategy = "rescale"
    elif is_noisy and not is_blurry:
        recommended_strategy = "despeckle"
    else:
        recommended_strategy = "standard"

    return QualityAssessmentResult(
        width=width,
        height=height,
        estimated_dpi=estimated_dpi,
        is_insufficient_resolution=is_insufficient_resolution,
        blur_score=blur_score,
        is_blurry=is_blurry,
        contrast_score=contrast_score,
        is_low_contrast=is_low_contrast,
        p1=p1,
        p5=p5,
        p95=p95,
        p99=p99,
        noise_score=noise_score,
        is_noisy=is_noisy,
        skew_angle=skew_angle,
        has_skew=has_skew,
        illumination_variance=illumination_variance,
        has_uneven_illumination=has_uneven_illumination,
        recommended_strategy=recommended_strategy,
        metadata={
            "total_pixels": total_pixels,
            "sampled_step": step,
            "best_projection_var": round(best_var, 2),
        },
    )


def stretch_contrast_grayscale(samples: bytes | bytearray, p1: int, p99: int) -> bytearray:
    """Perform linear dynamic range stretch mapping [p1, p99] -> [0, 255]."""
    lut = bytearray(256)
    diff = max(1, p99 - p1)
    for i in range(256):
        val = int((i - p1) * 255 / diff)
        lut[i] = max(0, min(255, val))

    out = bytearray(len(samples))
    for idx, b in enumerate(samples):
        out[idx] = lut[b]
    return out


def preprocess_image_adaptive(
    image_bytes: bytes,
    quality: QualityAssessmentResult | None = None,
    force_strategy: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Adaptively preprocess image bytes based on Document Quality Assessment.

    Returns:
        (preprocessed_image_bytes, preprocessing_metadata)
    """
    pix = _get_grayscale_pixmap(image_bytes)
    if quality is None:
        quality = assess_image_quality(pix)

    strategy = force_strategy or quality.recommended_strategy
    metadata: dict[str, Any] = {
        "applied_strategy": strategy,
        "quality_assessment": quality.to_dict(),
        "modified": False,
    }

    if strategy == "contrast_boost":
        stretched_samples = stretch_contrast_grayscale(pix.samples, quality.p1, quality.p99)
        new_pix = pymupdf.Pixmap(
            pymupdf.csGRAY, pix.width, pix.height, bytes(stretched_samples), False
        )
        preprocessed_bytes = new_pix.tobytes("pnm")
        metadata["modified"] = True
        metadata["contrast_stretch_range"] = [quality.p1, quality.p99]
        return preprocessed_bytes, metadata

    if strategy == "rescale" and quality.is_insufficient_resolution:
        # Scale up small / low-DPI images by 2x for OCR recognition
        scale_x = 2.0
        scale_y = 2.0
        new_w = int(pix.width * scale_x)
        new_h = int(pix.height * scale_y)
        rescaled_pix = pymupdf.Pixmap(pix, new_w, new_h, None)
        preprocessed_bytes = rescaled_pix.tobytes("pnm")
        metadata["modified"] = True
        metadata["rescaled_dimensions"] = [new_w, new_h]
        return preprocessed_bytes, metadata

    # Standard: preserve original image bytes without modification
    pnm_bytes = pix.tobytes("pnm")
    return pnm_bytes, metadata
