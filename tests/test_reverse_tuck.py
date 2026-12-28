import pytest
from app.box_styles.reverse_tuck import ReverseTuckBox


def test_blank_width_formula():
    """Formula: Blank Width = Glue Flap + 2W + 2L"""
    box = ReverseTuckBox()
    result = box.generate(length=70, width=40, depth=110, glue_flap=15)
    expected_width = 15 + 2 * 40 + 2 * 70
    assert result["blank_width"] == expected_width


def test_blank_height_greater_than_depth():
    """Blank height must always exceed the box depth, due to top/bottom flaps."""
    box = ReverseTuckBox()
    result = box.generate(length=70, width=40, depth=110)
    assert result["blank_height"] > 110


def test_lines_are_generated():
    box = ReverseTuckBox()
    result = box.generate(length=70, width=40, depth=110)
    assert len(result["cut_lines"]) > 0
    assert len(result["crease_lines"]) > 0


def _panels(**kw):
    g = ReverseTuckBox().generate(length=70, width=40, depth=110, **kw)
    return {p["id"]: p for p in g["panels"]}


def test_closures_are_on_opposite_panels():
    panels = _panels()
    assert panels["top_closure"]["parent"] == "front"
    assert panels["bottom_closure"]["parent"] == "back"


def test_closure_covers_box_width():
    ys = [y for _, y in _panels(thickness=0.4)["top_closure"]["points"]]
    assert max(ys) - min(ys) == pytest.approx(39.6)


def test_all_points_inside_blank():
    for size in [(70, 40, 110), (30, 25, 80), (150, 60, 200)]:
        g = ReverseTuckBox().generate(*size)
        for p in g["panels"]:
            for x, y in p["points"]:
                assert -0.01 <= x <= g["blank_width"] + 0.01
                assert -0.01 <= y <= g["blank_height"] + 0.01


def test_impossible_box_is_rejected():
    with pytest.raises(ValueError):
        ReverseTuckBox().generate(length=70, width=40, depth=20)


def test_tongue_stays_beyond_closure():
    panels = _panels()
    for end, d in (("top", -1), ("bottom", 1)):
        far = panels[f"{end}_tongue"]["hinge"][0][1]
        assert all((y - far) * d >= 0 for _, y in panels[f"{end}_tongue"]["points"])
