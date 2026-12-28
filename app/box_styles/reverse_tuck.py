import math

from app.box_styles.base import BoxStyle


def _clamp(value, low, high):
    return max(low, min(high, value))


def _pt(x, y):
    return (round(x, 3), round(y, 3))


def _arc(cx, cy, r, start, end, steps=6):
    """Points along a circular arc (degrees), used for rounded tongue corners."""
    out = []
    for i in range(steps + 1):
        a = math.radians(start + (end - start) * i / steps)
        out.append(_pt(cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


class ReverseTuckBox(BoxStyle):
    """
    Reverse Tuck End carton.

    Body (left to right): Glue Flap | W | L (front) | W | L (back)
      - top closure + tuck tongue on the FRONT panel
      - bottom closure + tuck tongue on the BACK panel (hence "reverse")
      - dust flaps on both ends of both W panels

    The geometry is defined once as a tree of panels. Cut lines, crease
    lines and the 3D preview are all derived from it.

    Default flap sizes are starting assumptions, not measured from a press.
    Friction/slit locks are not included yet. Board thickness is only
    applied to the closure depth and the tongue width.
    """

    def generate(self, length, width, depth, glue_flap=None, tuck_flap_depth=None,
                 dust_flap_depth=None, thickness=0.4, **kwargs):
        L, W, D, t = length, width, depth, thickness
        glue = glue_flap or round(_clamp(W * 0.35, 8, 20), 2)
        tongue = tuck_flap_depth or round(_clamp(W * 0.35, 10, 20), 2)
        dust = dust_flap_depth or round(min(W * 0.75, L / 2 - 1), 2)
        closure = round(W - t, 3)

        if closure <= 0 or dust <= 0 or L <= 4 * t:
            raise ValueError("Box is too small for this board thickness.")
        if glue >= W:
            raise ValueError("Glue flap must be narrower than the box width.")
        if tongue >= D / 2:
            raise ValueError("Tuck flap must be less than half the box depth.")
        if dust > L / 2:
            raise ValueError("Dust flaps must not exceed half the box length.")

        x1 = glue
        x2 = x1 + W
        x3 = x2 + L
        x4 = x3 + W
        x5 = x4 + L
        y1 = closure + tongue
        y2 = y1 + D

        panels = []

        def panel(name, parent, hinge, points, stage):
            panels.append({
                "id": name,
                "parent": parent,
                "hinge": [_pt(*p) for p in hinge] if hinge else None,
                "points": [_pt(*p) for p in points],
                "stage": stage,
            })

        def rect(xa, xb):
            return [(xa, y1), (xb, y1), (xb, y2), (xa, y2)]

        # Body. The front panel is the fixed root for folding.
        panel("front", None, None, rect(x2, x3), "body")
        panel("side_left", "front", [(x2, y1), (x2, y2)], rect(x1, x2), "body")
        panel("side_right", "front", [(x3, y1), (x3, y2)], rect(x3, x4), "body")
        panel("back", "side_right", [(x4, y1), (x4, y2)], rect(x4, x5), "body")

        taper = min(glue * 0.6, D * 0.1)
        panel("glue", "side_left", [(x1, y1), (x1, y2)],
              [(x1, y1), (0, y1 + taper), (0, y2 - taper), (x1, y2)], "body")

        # Dust flaps: small shoulder, then tapered sides.
        shoulder = min(2.0, dust * 0.2)
        slant = min(W * 0.15, dust * 0.5)
        for side, xa, xb in (("side_left", x1, x2), ("side_right", x3, x4)):
            for end, y, d in (("top", y1, -1), ("bottom", y2, 1)):
                panel(f"{side}_{end}_dust", side, [(xa, y), (xb, y)],
                      [(xa, y), (xa + 0.5, y + d * shoulder),
                       (xa + slant, y + d * dust), (xb - slant, y + d * dust),
                       (xb - 0.5, y + d * shoulder), (xb, y)], "dust")

        # Closures on opposite panels.
        r = min(tongue * 0.7, L * 0.2)
        for end, body, xa, xb, y, d in (("top", "front", x2, x3, y1, -1),
                                        ("bottom", "back", x4, x5, y2, 1)):
            far = y + d * closure
            tip = far + d * tongue
            panel(f"{end}_closure", body, [(xa, y), (xb, y)],
                  [(xa, y), (xa, far), (xb, far), (xb, y)], "closure")
            left = _arc(xa + t + r, tip - d * r, r, 180, 180 - d * 90)
            right = _arc(xb - t - r, tip - d * r, r, d * 90, 0)
            panel(f"{end}_tongue", f"{end}_closure", [(xa, far), (xb, far)],
                  [(xa, far)] + left + right + [(xb, far)], "closure")

        creases = [(*p["hinge"][0], *p["hinge"][1]) for p in panels if p["hinge"]]
        crease_keys = {frozenset(p["hinge"]) for p in panels if p["hinge"]}
        cuts, seen = [], set()
        for p in panels:
            pts = p["points"]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                key = frozenset((a, b))
                if a != b and key not in crease_keys and key not in seen:
                    seen.add(key)
                    cuts.append((*a, *b))

        mid_y = (y1 + y2) / 2
        labels = [((x1 + x2) / 2, mid_y, f"W\n{width}mm"),
                  ((x2 + x3) / 2, mid_y, f"FRONT L\n{length}mm"),
                  ((x3 + x4) / 2, mid_y, f"W\n{width}mm"),
                  ((x4 + x5) / 2, mid_y, f"BACK L\n{length}mm")]

        return {
            "blank_width": round(x5, 3),
            "blank_height": round(y2 + closure + tongue, 3),
            "panels": panels,
            "cut_lines": cuts,
            "crease_lines": creases,
            "labels": labels,
            "dimensions": {
                "horizontal_segments": [
                    (0, x1, f"{glue}mm"),
                    (x1, x2, f"{width}mm"),
                    (x2, x3, f"{length}mm"),
                    (x3, x4, f"{width}mm"),
                    (x4, x5, f"{length}mm"),
                ],
                "total_height": f"{depth}mm",
                "height_y_start": y1,
                "height_y_end": y2,
                "top_flap_height": f"{round(y1, 2)}mm",
                "top_flap_y_start": 0,
                "top_flap_y_end": y1,
                "top_flap_x": x2,
            },
        }
