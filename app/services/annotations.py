"""Size labels for panels and clearance measurements between placed boxes."""
import math


def _fmt(value):
    return f"{round(value, 1):g}"


def panel_labels(panels):
    """(x, y, text, font_size, vertical) for every panel, in blank coordinates."""
    out = []
    for p in panels:
        xs, ys = [x for x, _ in p["points"]], [y for _, y in p["points"]]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        text = f"{_fmt(w)} × {_fmt(h)}"
        vertical = w < h and w < len(text) * 2.2
        long, short = (h, w) if vertical else (w, h)
        size = min(4.0, long / (len(text) * 0.62), short * 0.6)
        out.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, text, round(size, 2), vertical))
    return out


def _extents(polygons, axis, step):
    """{strip: (low, high)} of a box across narrow strips taken along `axis`."""
    out = {}
    other = 1 - axis
    for pts in polygons:
        for p, q in zip(pts, pts[1:] + pts[:1]):
            lo, hi = sorted((p[axis], q[axis]))
            for i in range(math.ceil(lo / step - 0.5), math.floor(hi / step - 0.5) + 1):
                if p[axis] == q[axis]:
                    continue
                at = (i + 0.5) * step
                v = p[other] + (q[other] - p[other]) * (at - p[axis]) / (q[axis] - p[axis])
                low, high = out.get(i, (v, v))
                out[i] = (min(low, v), max(high, v))
    return out


def _nearest(profiles, step):
    """For each box, the closest box that follows it: (distance, strip position, start, end)."""
    found = []
    for i, a in enumerate(profiles):
        best = None
        for j, b in enumerate(profiles):
            if i == j:
                continue
            shared = a.keys() & b.keys()
            if len(shared) < 0.25 * min(len(a), len(b)):
                continue  # only the tips pass each other: a diagonal neighbour
            gaps = [(b[s][0] - a[s][1], s) for s in shared if b[s][0] >= a[s][1] - 0.01]
            if gaps:
                distance = min(g for g, _ in gaps)
                strips = sorted(s for g, s in gaps if g - distance < 0.05)
                s = strips[len(strips) // 2]
                if best is None or distance < best[0]:
                    best = (distance, (s + 0.5) * step, a[s][1], b[s][0])
        if best:
            found.append(best)
    return found


def clearances(panels, nesting, step=0.5):
    """
    Straight horizontal and vertical distances on the sheet.
    Returns a list of (x1, y1, x2, y2, text) measurement lines.
    """
    boxes = [[[(a * x + c * y + e, b * x + d * y + f) for x, y in p["points"]] for p in panels]
             for a, b, c, d, e, f in nesting["placements"]]
    lines = []
    for distance, y, x1, x2 in _nearest([_extents(b, 1, step) for b in boxes], step):
        lines.append((x1, y, x2, y, _fmt(distance)))
    for distance, x, y1, y2 in _nearest([_extents(b, 0, step) for b in boxes], step):
        lines.append((x, y1, x, y2, _fmt(distance)))

    # From the sheet edges to the closest point of any box.
    pts = [pt for b in boxes for poly in b for pt in poly]
    sw, sh = nesting["sheet_width_mm"], nesting["sheet_height_mm"]
    left, right = min(pts), max(pts)
    top, bottom = min(pts, key=lambda p: p[1]), max(pts, key=lambda p: p[1])
    lines += [(0, left[1], left[0], left[1], _fmt(left[0])),
              (right[0], right[1], sw, right[1], _fmt(sw - right[0])),
              (top[0], 0, top[0], top[1], _fmt(top[1])),
              (bottom[0], bottom[1], bottom[0], sh, _fmt(sh - bottom[1]))]
    return lines
