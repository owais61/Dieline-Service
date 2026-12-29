import svgwrite


def build_sheet_svg(geometry: dict, nesting: dict, header_lines: list = None, margin: float = 14) -> str:
    """Draws every placed blank on the sheet, with the gripper strip shaded."""
    sw, sh = nesting["sheet_width_mm"], nesting["sheet_height_mm"]
    total_w, total_h = sw + 2 * margin, sh + 2 * margin
    dwg = svgwrite.Drawing(size=(f"{total_w}mm", f"{total_h}mm"), viewBox=f"0 0 {total_w} {total_h}")

    for i, line in enumerate(header_lines or []):
        dwg.add(dwg.text(line, insert=(margin, 5 + i * 5), font_size="4px", fill="black"))

    dwg.add(dwg.rect(insert=(margin, margin), size=(sw, sh), fill="white", stroke="gray", stroke_width=0.6))
    gripper = nesting["gripper_mm"]
    if gripper:
        dwg.add(dwg.rect(insert=(margin, margin + sh - gripper), size=(sw, gripper), fill="#d9d9d9"))
        dwg.add(dwg.text(f"GRIPPER {gripper} mm", insert=(margin + sw / 2, margin + sh - gripper / 2 + 1.5),
                         font_size="4px", text_anchor="middle", fill="black"))

    for a, b, c, d, e, f in nesting["placements"]:
        for lines, color in ((geometry["cut_lines"], "red"), (geometry["crease_lines"], "green")):
            path = " ".join(
                f"M{a * x1 + c * y1 + e + margin:.2f},{b * x1 + d * y1 + f + margin:.2f} "
                f"L{a * x2 + c * y2 + e + margin:.2f},{b * x2 + d * y2 + f + margin:.2f}"
                for x1, y1, x2, y2 in lines
            )
            extra = {"stroke_dasharray": "2,1"} if color == "green" else {}
            dwg.add(dwg.path(d=path, fill="none", stroke=color, stroke_width=0.4, **extra))

    return dwg.tostring()
