import itertools

import pytest

from app.box_styles.reverse_tuck import ReverseTuckBox
from app.services.nesting import calculate_nesting, to_mm


def box(*size):
    return ReverseTuckBox().generate(*(size or (70, 40, 110)))


def shapes(geometry, nesting):
    """Every placed panel polygon, grouped by box."""
    return [[[(a * x + c * y + e, b * x + d * y + f) for x, y in p["points"]] for p in geometry["panels"]]
            for a, b, c, d, e, f in nesting["placements"]]


def test_inch_to_mm_conversion():
    assert round(to_mm(1, "inch"), 2) == 25.4
    assert to_mm(100, "mm") == 100


@pytest.mark.parametrize("size,sheet", [((70, 40, 110), (914, 635)), ((40, 30, 80), (500, 700)),
                                        ((150, 60, 200), (1020, 720)), ((95, 55, 150), (600, 450))])
def test_boxes_stay_inside_printable_area_and_never_overlap(size, sheet):
    shapely = pytest.importorskip("shapely")
    geometry = box(*size)
    nesting = calculate_nesting(*sheet, geometry, margin_mm=5, gripper_mm=12, tail_mm=6, gap_mm=3)
    outlines = [shapely.union_all([shapely.Polygon(p) for p in b]) for b in shapes(geometry, nesting)]
    for o in outlines:
        x0, y0, x1, y1 = o.bounds
        assert x0 >= 5 - 0.01 and y0 >= 6 - 0.01
        assert x1 <= sheet[0] - 5 + 0.01 and y1 <= sheet[1] - 12 + 0.01
    for a, b in itertools.combinations(outlines, 2):
        assert a.distance(b) >= 3 - 0.05


def test_never_worse_than_straight_grid():
    n = calculate_nesting(914, 635, box())
    assert n["total_boxes"] >= n["straight_grid_boxes"] > 0


def test_keep_grain_never_turns_by_90_degrees():
    n = calculate_nesting(914, 635, box(), keep_grain=True)
    assert all(m[1] == 0 and m[2] == 0 for m in n["placements"])


def test_bigger_gripper_never_adds_boxes():
    a = calculate_nesting(914, 635, box(), gripper_mm=0)["total_boxes"]
    b = calculate_nesting(914, 635, box(), gripper_mm=60)["total_boxes"]
    assert b <= a


def test_box_too_big_raises_error():
    with pytest.raises(ValueError):
        calculate_nesting(150, 150, box())


def test_clearances_report_real_distances():
    from app.services.annotations import clearances
    geometry = box()
    nesting = calculate_nesting(457.2, 635, geometry, gap_mm=3)
    lines = clearances(geometry["panels"], nesting)
    values = [float(t) for *_, t in lines]
    assert min(values) >= 3 - 0.05
    for x1, y1, x2, y2, text in lines:
        assert x1 == x2 or y1 == y2
        assert abs((x2 - x1) + (y2 - y1) - float(text)) <= 0.06


@pytest.mark.parametrize("gap", [0, 3, 6, 10])
def test_columns_are_closed_up_to_the_requested_gap(gap):
    from app.services.annotations import clearances
    geometry = box()
    nesting = calculate_nesting(457.2, 635, geometry, gap_mm=gap)
    between = [float(t) for *_, t in clearances(geometry["panels"], nesting)[:-4]]
    assert between and all(abs(v - gap) <= 0.6 for v in between)


def test_spare_width_is_shared_between_both_sides():
    from app.services.annotations import clearances
    geometry = box()
    nesting = calculate_nesting(457.2, 635, geometry, gap_mm=10)
    left, right = [float(t) for *_, t in clearances(geometry["panels"], nesting)[-4:-2]]
    assert abs(left - right) <= 0.2
