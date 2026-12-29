import svgwrite


def build_sheet_svg(geometry: dict, nesting: dict, header_lines: list = None, margin: float = 14) -> str:
    """Draws every placed blank on the sheet, with the gripper strip shaded."""
    sw, sh = nesting["sheet_width_mm"], nesting["sheet_height_mm"]
    total_w, total_h = sw + 2 * margin, sh + 2 * margin
    dwg = svgwrite.Drawing(size=(f"{total_w}mm", f"{total_h}mm"), viewBox=f"0 0 {total_w} {total_h}")

    for i, line in enumerate(header_lines or []):
        dwg.add(dwg.text(line, insert=(margin, 5 + i * 5), font_size="4.5px", fill="black"))

    dwg.add(dwg.rect(insert=(margin, margin), size=(sw, sh), fill="white", stroke="gray", stroke_width=0.6))
    gripper = nesting["gripper_mm"]
    if gripper:
        dwg.add(dwg.rect(insert=(margin, margin + sh - gripper), size=(sw, gripper), fill="#d9d9d9"))
        dwg.add(dwg.text(f"GRIPPER {gripper} mm", insert=(margin + sw / 2, margin + sh - gripper / 2 + 1.5),
                         font_size="4px", text_anchor="middle", fill="black"))

    bw, bh = geometry["blank_width"], geometry["blank_height"]
    for number, (a, b, c, d, e, f) in enumerate(nesting["placements"], 1):
        for lines, color in ((geometry["cut_lines"], "red"), (geometry["crease_lines"], "green")):
            path = " ".join(
                f"M{a * x1 + c * y1 + e + margin:.2f},{b * x1 + d * y1 + f + margin:.2f} "
                f"L{a * x2 + c * y2 + e + margin:.2f},{b * x2 + d * y2 + f + margin:.2f}"
                for x1, y1, x2, y2 in lines
            )
            extra = {"stroke_dasharray": "2,1"} if color == "green" else {}
            dwg.add(dwg.path(d=path, fill="none", stroke=color, stroke_width=0.4, **extra))

        cx, cy = a * bw / 2 + c * bh / 2 + e + margin, b * bw / 2 + d * bh / 2 + f + margin
        size = min(bw, bh) * 0.22
        dwg.add(dwg.text(str(number), insert=(cx, cy + size * 0.35), font_size=f"{size:.1f}px",
                         text_anchor="middle", fill="#1b4fd1"))

    return dwg.tostring()
