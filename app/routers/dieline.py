from fastapi import APIRouter
from fastapi.responses import Response

from app.models.schemas import DielineRequest, SheetLayoutRequest
from app.box_styles.reverse_tuck import ReverseTuckBox
from app.services.annotations import panel_labels
from app.services.svg_generator import build_svg
from app.services.pdf_export import svg_to_pdf, svg_to_png
from app.services.nesting import calculate_nesting, to_mm
from app.services.sheet_svg_generator import build_sheet_svg

router = APIRouter(prefix="/api/dieline", tags=["Dieline"])


def _generate_svg_string(payload: DielineRequest) -> str:
    box = ReverseTuckBox()
    geometry = box.generate(
        length=payload.length,
        width=payload.width,
        depth=payload.depth,
        glue_flap=payload.glue_flap,
        tuck_flap_depth=payload.tuck_flap_depth,
        dust_flap_depth=payload.dust_flap_depth,
        thickness=payload.thickness,
    )
    header_lines = [
        "Reverse Tuck Box - Dieline",
        f"Length {payload.length}(MM) X Width {payload.width}(MM) X Depth {payload.depth}(MM)",
        "Sizes are width x height in mm",
    ]
    return build_svg(
        blank_width=geometry["blank_width"],
        blank_height=geometry["blank_height"],
        cut_lines=geometry["cut_lines"],
        crease_lines=geometry["crease_lines"],
        labels=panel_labels(geometry["panels"]),
        dimensions=geometry.get("dimensions"),
        header_lines=header_lines,
    )


@router.post("/reverse-tuck/geometry")
def reverse_tuck_geometry(payload: DielineRequest):
    """Panel tree used by the 3D folding preview."""
    g = ReverseTuckBox().generate(**payload.model_dump(
        include={"length", "width", "depth", "glue_flap", "tuck_flap_depth",
                 "dust_flap_depth", "thickness"}))
    return {"labels": panel_labels(g["panels"]), **{k: g[k] for k in ("blank_width", "blank_height", "panels")}}


@router.post("/reverse-tuck/svg")
def reverse_tuck_svg(payload: DielineRequest):
    """Returns SVG for direct browser preview - embeddable in an <img> tag."""
    svg_string = _generate_svg_string(payload)
    return Response(content=svg_string, media_type="image/svg+xml")


@router.post("/reverse-tuck/pdf")
def reverse_tuck_pdf(payload: DielineRequest):
    """Returns a print-ready PDF."""
    svg_string = _generate_svg_string(payload)
    pdf_bytes = svg_to_pdf(svg_string)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=reverse_tuck_dieline.pdf"},
    )


@router.post("/reverse-tuck/png")
def reverse_tuck_png(payload: DielineRequest):
    """Returns a PNG image, useful for thumbnails."""
    svg_string = _generate_svg_string(payload)
    png_bytes = svg_to_png(svg_string)
    return Response(content=png_bytes, media_type="image/png")


def _run_nesting(payload: SheetLayoutRequest):
    box = ReverseTuckBox()
    geometry = box.generate(
        length=payload.length,
        width=payload.width,
        depth=payload.depth,
        glue_flap=payload.glue_flap,
        tuck_flap_depth=payload.tuck_flap_depth,
        dust_flap_depth=payload.dust_flap_depth,
        thickness=payload.thickness,
    )
    sheet_w_mm = to_mm(payload.sheet_width, payload.unit)
    sheet_h_mm = to_mm(payload.sheet_height, payload.unit)

    nesting = calculate_nesting(
        sheet_width_mm=sheet_w_mm,
        sheet_height_mm=sheet_h_mm,
        geometry=geometry,
        margin_mm=payload.margin,
        gripper_mm=payload.gripper,
        tail_mm=payload.tail,
        gap_mm=payload.gap,
        keep_grain=payload.keep_grain,
    )
    return geometry, nesting


def _sheet_svg(payload: SheetLayoutRequest) -> str:
    geometry, nesting = _run_nesting(payload)
    header = [
        f"Box {payload.length} x {payload.width} x {payload.depth} mm",
        f"Sheet {nesting['sheet_width_mm']} x {nesting['sheet_height_mm']} mm | "
        f"{nesting['total_boxes']} ups | {nesting['layout']} | Waste {nesting['waste_percent']}%",
        "Black: part size (width x height, mm). Blue: straight distance between boxes and to sheet edges, mm.",
    ]
    return build_sheet_svg(geometry, nesting, header)


@router.post("/reverse-tuck/sheet-layout/info")
def reverse_tuck_sheet_info(payload: SheetLayoutRequest):
    """Returns layout stats only - no drawing."""
    _, nesting = _run_nesting(payload)
    return {k: v for k, v in nesting.items() if k != "placements"}


@router.post("/reverse-tuck/sheet-layout/svg")
def reverse_tuck_sheet_svg(payload: SheetLayoutRequest):
    """Returns the full sheet with every box placed."""
    return Response(content=_sheet_svg(payload), media_type="image/svg+xml")


@router.post("/reverse-tuck/sheet-layout/pdf")
def reverse_tuck_sheet_pdf(payload: SheetLayoutRequest):
    """Returns the full sheet layout as a print-ready PDF."""
    return Response(
        content=svg_to_pdf(_sheet_svg(payload)),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=sheet_layout.pdf"},
    )
