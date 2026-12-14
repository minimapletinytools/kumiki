from tools.check_joint_docs import check


def test_joints_page_is_complete():
    problems, _notes = check()
    assert problems == []
