import math

import svgwrite

from app.services.annotations import clearances, panel_labels


def build_sheet_svg(geometry: dict, nesting: dict, header_lines: list = None, margin: float = 20) -> str:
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
    labels = panel_labels(geometry["panels"])
    front = next(p for p in geometry["panels"] if p["id"] == "front")["points"]
    fx = sum(x for x, _ in front) / len(front)
    fy = sum(y for _, y in front) / len(front) - bh * 0.08
    for number, (a, b, c, d, e, f) in enumerate(nesting["placements"], 1):
        for lines, color in ((geometry["cut_lines"], "red"), (geometry["crease_lines"], "green")):
            path = " ".join(
                f"M{a * x1 + c * y1 + e + margin:.2f},{b * x1 + d * y1 + f + margin:.2f} "
                f"L{a * x2 + c * y2 + e + margin:.2f},{b * x2 + d * y2 + f + margin:.2f}"
                for x1, y1, x2, y2 in lines
            )
            extra = {"stroke_dasharray": "2,1"} if color == "green" else {}
            dwg.add(dwg.path(d=path, fill="none", stroke=color, stroke_width=0.4, **extra))

        # Panel sizes turn with their box but are never written upside down.
        angle = math.degrees(math.atan2(b, a))
        angle = angle - 180 if angle > 90 else angle + 180 if angle < -90 else angle
        for x, y, text, size, vertical in labels:
            px, py = a * x + c * y + e + margin, b * x + d * y + f + margin
            turn = angle - 90 if vertical else angle
            turn = turn + 180 if turn < -90 else turn
            dwg.add(dwg.text(text, insert=(px, py + size * 0.35), font_size=f"{size}px",
                             text_anchor="middle", fill="black", transform=f"rotate({turn:g},{px:.2f},{py:.2f})"))
        px, py = a * fx + c * fy + e + margin, b * fx + d * fy + f + margin
        dwg.add(dwg.text(f"#{number}", insert=(px, py), font_size=f"{min(bw, bh) * 0.07:.1f}px",
                         text_anchor="middle", fill="#1b4fd1"))

    # Blue lines: real horizontal and vertical distances in mm.
    for x1, y1, x2, y2, text in clearances(geometry["panels"], nesting):
        x1, y1, x2, y2 = (v + margin for v in (x1, y1, x2, y2))
        across = y1 == y2
        dwg.add(dwg.line((x1, y1), (x2, y2), stroke="#1b4fd1", stroke_width=0.4))
        for x, y in ((x1, y1), (x2, y2)):
            tick = ((x, y - 1.5), (x, y + 1.5)) if across else ((x - 1.5, y), (x + 1.5, y))
            dwg.add(dwg.line(*tick, stroke="#1b4fd1", stroke_width=0.4))
        at = ((x1 + x2) / 2, y1 - 1) if across else (x1 + 1.5, (y1 + y2) / 2 + 1.2)
        dwg.add(dwg.text(text, insert=at, font_size="3.5px", fill="#1b4fd1",
                         text_anchor="middle" if across else "start"))

    return dwg.tostring()
