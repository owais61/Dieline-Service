"""
Sheet layout search.

Tries several arrangements of the blank on the usable area of a sheet and
keeps the one with the most boxes:
  - straight grid, upright or turned 90 degrees
  - rows or columns that interlock, optionally turning every second one 180 degrees
  - two blocks with different directions, to fill a leftover strip

It returns the best layout it finds. It is not a proof of the true maximum.
"""
import math

from app.services.annotations import _extents, _nearest

MM_PER_INCH = 25.4
EPS = 1e-6


def to_mm(value: float, unit: str) -> float:
    """Converts a sheet dimension to mm (all internal geometry is in mm)."""
    if unit.lower() in ("inch", "in", "inches"):
        return value * MM_PER_INCH
    return value


def _profiles(panels, bw, step):
    """Lowest and highest y of the blank in each narrow vertical strip."""
    n = int(math.ceil(bw / step - EPS))
    top, bottom = [math.inf] * n, [-math.inf] * n
    for p in panels:
        pts = p["points"]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            lo, hi = min(x1, x2), max(x1, x2)
            for i in range(max(0, int(lo / step) - 1), min(n, int(hi / step) + 1)):
                a, b = max(lo, i * step), min(hi, (i + 1) * step)
                if a > b + EPS:
                    continue
                ys = [y1, y2] if x1 == x2 else [y1 + (y2 - y1) * (x - x1) / (x2 - x1) for x in (a, b)]
                top[i] = min(top[i], *ys)
                bottom[i] = max(bottom[i], *ys)
    return top, bottom


def _spread(values, reach, pick):
    return [pick(values[max(0, i - reach):i + reach + 1]) for i in range(len(values))]


def _row_pitch(upper, lower, shift, period, gap):
    """Smallest vertical distance between two rows offset sideways by `shift` strips."""
    bottom, top = upper[1], lower[0]
    n = len(bottom)
    pitch = 0.0
    for k in (-2, -1, 0, 1):
        dx = shift + k * period
        for i in range(max(0, dx), min(n, n + dx)):
            pitch = max(pitch, bottom[i] - top[i - dx])
    return pitch + gap


def _grid(uw, uh, w, h, gap):
    cols = max(0, int((uw + gap + EPS) // (w + gap)))
    rows = max(0, int((uh + gap + EPS) // (h + gap)))
    return [(c * (w + gap), r * (h + gap)) for r in range(rows) for c in range(cols)]


def _interlocked(uw, uh, bw, bh, gap, shapes, step):
    """Best row-interlocked layout as [(x, y, flipped), ...]."""
    best = []
    period = int(math.ceil((bw + gap) / step - EPS))
    pitch_x = period * step
    reach = int(math.ceil(gap / step))
    upright, turned = shapes
    for other, flipped in ((upright, False), (turned, True)):
        a = (upright[0], upright[1])
        b = (other[0], other[1])
        a_wide = (_spread(a[0], reach, min), _spread(a[1], reach, max))
        b_wide = (_spread(b[0], reach, min), _spread(b[1], reach, max))
        same = max(_row_pitch(a_wide, a, 0, period, gap), _row_pitch(b_wide, b, 0, period, gap))
        for shift in range(0, period, 2):
            down = _row_pitch(a_wide, b, shift, period, gap)
            up = _row_pitch(b_wide, a, -shift, period, gap)
            up = max(up, same - down)
            boxes, y, row = [], 0.0, 0
            while y + bh <= uh + EPS:
                x = shift * step if row % 2 else 0.0
                while x + bw <= uw + EPS:
                    boxes.append((x, y, flipped and row % 2 == 1))
                    x += pitch_x
                y += down if row % 2 == 0 else up
                row += 1
            if len(boxes) > len(best):
                best = boxes
    return best


def _compact(placements, panels, axis, start, gap, step=0.5):
    """
    Slides every box towards the left (axis 0) or top (axis 1) until it is
    exactly `gap` from the box or margin that stops it. Boxes only ever move
    closer to the start, so the layout stays on the sheet.
    """
    other = 1 - axis
    # Boxes already `gap` or more apart sideways must not block each other.
    reach = max(0, int(math.ceil(gap / step)) - 2)
    boxes = []
    for index, (a, b, c, d, e, f) in enumerate(placements):
        polys = [[(a * x + c * y + e, b * x + d * y + f) for x, y in p["points"]] for p in panels]
        low = min(p[other] for poly in polys for p in poly)
        first = int(low // step)
        # Re-express as (position across, position along) for _profiles.
        local = [{"points": [(p[other] - first * step, p[axis]) for p in poly]} for poly in polys]
        width = max(x for poly in local for x, _ in poly["points"])
        near, far = _profiles(local, width, step)
        boxes.append((min(near), index, first, near, far))

    shifts = [0.0] * len(boxes)
    for _ in range(4):  # a box can move again once the one ahead of it has moved
        changed = False
        for lead, index, first, near, far in sorted(boxes):
            room = lead - shifts[index] - start
            for _, o_index, o_first, o_near, o_far in boxes:
                offset = first - o_first
                if o_index == index or offset > len(o_far) + reach or -offset > len(near) + reach:
                    continue
                o_shift = shifts[o_index]
                for i, edge in enumerate(near):
                    for j in range(max(0, i + offset - reach), min(len(o_far), i + offset + reach + 1)):
                        # Only what lies ahead of this box can stop it.
                        if o_near[j] - o_shift <= edge - shifts[index]:
                            room = min(room, edge - shifts[index] - (o_far[j] - o_shift) - gap)
            if room > 0.01:
                shifts[index] += room
                changed = True
        if not changed:
            break

    moved = [list(m) for m in placements]
    for index, shift in enumerate(shifts):
        moved[index][4 + axis] -= shift
    return [tuple(m) for m in moved]


def _polygons(placements, panels):
    return [[[(a * x + c * y + e, b * x + d * y + f) for x, y in p["points"]] for p in panels]
            for a, b, c, d, e, f in placements]


def _stagger_columns(placements, panels, left, bottom, gap):
    """
    In a straight grid, flaps of neighbouring columns can block each other.
    Try moving every second column down a little, and keep the offset that
    lets the columns come closest.
    """
    lefts = [round(min(x for poly in box for x, _ in poly)) for box in _polygons(placements, panels)]
    columns = sorted(set(lefts))
    if len(columns) < 2 or len(placements) > 40:  # too slow to search on large sheets
        return _compact(placements, panels, 0, left, gap)

    lowest = max(y for box in _polygons(placements, panels) for poly in box for _, y in poly)
    best, best_score = None, None
    for offset in range(0, int(min(bottom - lowest, 60)) + 1, 2):
        trial = [m[:5] + (m[5] + offset,) if columns.index(x) % 2 else m for m, x in zip(placements, lefts)]
        trial = _compact(trial, panels, 0, left, gap)
        found = _nearest([_extents(b, 1, 0.5) for b in _polygons(trial, panels)], 0.5)
        score = max((d for d, *_ in found), default=0)
        if best is None or score < best_score - 0.5:
            best, best_score = trial, score
        if best_score <= gap + 0.5:
            break
    return best


def calculate_nesting(sheet_width_mm, sheet_height_mm, geometry, margin_mm=5.0,
                      gripper_mm=12.0, tail_mm=5.0, gap_mm=3.0, keep_grain=False) -> dict:
    """
    gripper_mm is the unprintable strip at the bottom edge where the press
    holds the sheet, tail_mm is the top edge, margin_mm is left and right.
    keep_grain=True forbids 90 degree turns.

    Each placement is a matrix (a, b, c, d, e, f) mapping blank coordinates
    to sheet coordinates: X = a*x + c*y + e, Y = b*x + d*y + f.
    """
    usable_w = sheet_width_mm - 2 * margin_mm
    usable_h = sheet_height_mm - gripper_mm - tail_mm
    if usable_w <= 0 or usable_h <= 0:
        raise ValueError("No usable area left after the gripper and margins.")

    bw, bh = geometry["blank_width"], geometry["blank_height"]
    if (usable_w / bw + 1) * (usable_h / bh + 1) > 2000:
        raise ValueError("Sheet is too large compared to the box. Check the units.")

    panels = geometry["panels"]
    step = max(1.0, bw / 300)
    turned_panels = [{"points": [(bw - x, bh - y) for x, y in p["points"]]} for p in panels]
    shapes = (_profiles(panels, bw, step), _profiles(turned_panels, bw, step))

    # The same search on the blank mirrored across its diagonal interlocks columns.
    def mirrored(ps):
        return [{"points": [(y, x) for x, y in p["points"]]} for p in ps]

    step_y = max(1.0, bh / 300)
    side_shapes = (_profiles(mirrored(panels), bh, step_y), _profiles(mirrored(turned_panels), bh, step_y))

    candidates = []  # (name, [matrix, ...])

    def place(x, y, flipped, rotated, ox=0.0, oy=0.0):
        a, b, c, d, e, f = (-1, 0, 0, -1, x + bw, y + bh) if flipped else (1, 0, 0, 1, x, y)
        if rotated:  # turn the whole frame by 90 degrees
            a, b, c, d, e, f = -b, a, -d, c, rotated - f, e
        return (a, b, c, d, e + margin_mm + ox, f + tail_mm + oy)

    for rotated in ((False,) if keep_grain else (False, True)):
        fw, fh = (usable_h, usable_w) if rotated else (usable_w, usable_h)
        turn = usable_w if rotated else 0
        angle = "turned 90°" if rotated else "upright"
        candidates.append((f"Straight grid, {angle}",
                           [place(x, y, False, turn) for x, y in _grid(fw, fh, bw, bh, gap_mm)]))
        candidates.append((f"Interlocked rows, {angle}",
                           [place(x, y, fl, turn) for x, y, fl in
                            _interlocked(fw, fh, bw, bh, gap_mm, shapes, step)]))
        candidates.append((f"Interlocked columns, {angle}",
                           [place(x, y, fl, turn) for y, x, fl in
                            _interlocked(fh, fw, bh, bw, gap_mm, side_shapes, step_y)]))

    if not keep_grain:
        for first_turned in (False, True):
            w1, h1 = (bh, bw) if first_turned else (bw, bh)
            for split_x in (True, False):
                size, total = (w1, usable_w) if split_x else (h1, usable_h)
                for k in range(1, int((total + gap_mm) // (size + gap_mm)) + 1):
                    used = k * (size + gap_mm)
                    boxes = []
                    for turned, ox, oy, aw, ah in (
                        (first_turned, 0, 0,
                         used - gap_mm if split_x else usable_w,
                         usable_h if split_x else used - gap_mm),
                        (not first_turned, used if split_x else 0, 0 if split_x else used,
                         usable_w - used if split_x else usable_w,
                         usable_h if split_x else usable_h - used),
                    ):
                        w, h = (bh, bw) if turned else (bw, bh)
                        for x, y in _grid(aw, ah, w, h, gap_mm):
                            if turned:
                                boxes.append((0, 1, -1, 0, x + bh + margin_mm + ox, y + tail_mm + oy))
                            else:
                                boxes.append(place(x, y, False, 0, ox, oy))
                    candidates.append(("Mixed directions", boxes))

    name, placements = max(candidates, key=lambda c: len(c[1]))
    if not placements:
        raise ValueError("Box does not fit on the sheet at all.")

    # Close up the slack that uneven flaps leave between boxes.
    placements = _compact(placements, panels, 1, tail_mm, gap_mm)
    if name.startswith("Straight"):
        placements = _stagger_columns(placements, panels, margin_mm, sheet_height_mm - gripper_mm, gap_mm)
    else:
        placements = _compact(placements, panels, 0, margin_mm, gap_mm)

    # Share the spare width equally between the left and right sides.
    xs = [x for box in _polygons(placements, panels) for poly in box for x, _ in poly]
    centre = (sheet_width_mm - min(xs) - max(xs)) / 2
    placements = [m[:4] + (m[4] + centre, m[5]) for m in placements]

    area = 0.0
    for p in panels:
        pts = p["points"]
        area += abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2
    grid_count = max(len(c[1]) for c in candidates if c[0].startswith("Straight"))

    return {
        "layout": name,
        "total_boxes": len(placements),
        "straight_grid_boxes": grid_count,
        "waste_percent": round((1 - len(placements) * area / (sheet_width_mm * sheet_height_mm)) * 100, 2),
        "sheet_width_mm": round(sheet_width_mm, 2),
        "sheet_height_mm": round(sheet_height_mm, 2),
        "margin_mm": margin_mm,
        "gripper_mm": gripper_mm,
        "tail_mm": tail_mm,
        "placements": placements,
    }
