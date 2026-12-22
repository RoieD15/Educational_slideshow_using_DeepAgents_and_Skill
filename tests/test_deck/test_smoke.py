from deck_generator.deck import run_smoke_check


def test_smoke_check_builds_one_slide():
    assert run_smoke_check()["slides"] == 1
