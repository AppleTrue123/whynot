from eval.seeded_defects import run


def test_seeded_defect_evaluation_runs():
    table = run()
    assert "| **All** |" in table
    assert "false \"likely\" reason: 0 of" in table
