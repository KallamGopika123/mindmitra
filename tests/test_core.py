from app import base_level, risk_points, track_for


def test_phq_cutoffs():
    scores = (0, 4, 5, 9, 10, 14, 15, 27)
    assert [base_level("phq", s) for s in scores] == [0, 0, 1, 1, 2, 2, 3, 3]


def test_gds_cutoffs():
    scores = (0, 4, 5, 8, 9, 11, 12, 15)
    assert [base_level("gds", s) for s in scores] == [0, 0, 1, 1, 2, 2, 3, 3]


def test_age_tracks():
    ages = (10, 13, 17, 18, 59, 60)
    assert [track_for(a) for a in ages] == ["child", "teen", "teen", "adult", "adult", "older"]


def test_risk_points():
    ctx = {"weeks": 6, "sleep": "poor", "support": "none"}
    assert risk_points(ctx) == 3
