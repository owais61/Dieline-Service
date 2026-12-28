from fastapi import HTTPException


def _cairosvg():
    # Imported on demand: it needs the native Cairo library, and without it
    # the SVG output and 3D preview should still run.
    try:
        import cairosvg
    except (ImportError, OSError):
        raise HTTPException(503, "PDF/PNG ke liye Cairo library install karni hogi (README dekhein).")
    return cairosvg


def svg_to_pdf(svg_string: str) -> bytes:
    """Converts an SVG string to print-ready PDF bytes."""
    return _cairosvg().svg2pdf(bytestring=svg_string.encode("utf-8"))


def svg_to_png(svg_string: str, scale: float = 4.0) -> bytes:
    """Converts an SVG string to PNG bytes."""
    return _cairosvg().svg2png(bytestring=svg_string.encode("utf-8"), scale=scale)
