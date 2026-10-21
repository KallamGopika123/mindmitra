from app import base_level, final_level

FEW = {"weeks": 1, "sleep": "ok", "support": "yes"}                    # 0 risk points
TWO = {"weeks": 6, "sleep": "poor", "support": "yes"}                  # 2 risk points
THREE = {"weeks": 6, "sleep": "poor", "support": "none"}               # 3 risk points
ALL = {"weeks": 6, "sleep": "poor", "support": "none", "substance": "yes",
       "history": "yes", "function": "struggling"}                     # 6 risk points


def test_two_risk_points_do_not_escalate():
    assert final_level("phq", 7, TWO)[0] == 1          # mild stays mild


def test_three_points_raise_mild_to_moderate():
    assert final_level("phq", 7, THREE)[0] == 2


def test_three_points_raise_moderate_to_severe():
    assert final_level("phq", 12, THREE)[0] == 3


def test_minimal_is_never_escalated():
    assert final_level("phq", 2, ALL)[0] == 0


def test_severe_stays_at_cap():
    assert final_level("phq", 22, ALL)[0] == 3


def test_context_never_lowers_the_level():
    for inst, top in (("phq", 27), ("gds", 15)):
        for score in range(top + 1):
            for ctx in (FEW, TWO, THREE, ALL):
                assert final_level(inst, score, ctx)[0] >= base_level(inst, score)


def test_gds_positive_screen_is_moderate_and_can_be_raised():
    assert final_level("gds", 6, FEW)[0] == 2           # positive screen, no extra risk
    assert final_level("gds", 6, THREE)[0] == 3         # 3 risk points raise it one step
    assert final_level("gds", 3, THREE)[0] == 0         # below the cut-off stays minimal


def test_gds_never_gives_mild():
    assert {final_level("gds", s, FEW)[0] for s in range(16)} == {0, 2}


def test_selfharm_yes_gives_crisis_and_severe():
    level, crisis, _ = final_level("phq", 0, FEW, selfharm=True)
    assert crisis is True and level == 3


def test_item9_gives_crisis_and_at_least_moderate():
    level, crisis, _ = final_level("phq", 3, FEW, item9=1)
    assert crisis is True and level == 2


def test_no_crisis_when_item9_is_zero_and_no_selfharm():
    assert final_level("phq", 3, FEW, item9=0)[1] is False
