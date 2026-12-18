import pytest

from app.broker.topics import TopicError, check_filter, check_topic, matches


@pytest.mark.parametrize("flt, topic, expected", [
    ("sensors/lab/temperature", "sensors/lab/temperature", True),
    ("sensors/lab/temperature", "sensors/lab/humidity", False),
    ("sensors/+/temperature", "sensors/greenhouse/temperature", True),
    ("sensors/+/temperature", "sensors/greenhouse/humidity", False),
    ("sensors/#", "sensors/lab/co2", True),
    ("sensors/lab/#", "sensors/office/co2", False),
    ("#", "sensors/lab/co2", True),
    ("sensors/+", "sensors/lab/co2", False),
    ("sensors/lab/temperature/x", "sensors/lab/temperature", False),
])
def test_matching(flt, topic, expected):
    assert matches(flt, topic) is expected


@pytest.mark.parametrize("bad", ["", "sensors//lab", "/sensors", "sensors/Lab", "sensors/+/temperature", "sensors/#", "a/" * 10 + "b"])
def test_bad_topics_are_refused(bad):
    with pytest.raises(TopicError):
        check_topic(bad)


@pytest.mark.parametrize("bad", ["sensors/#/temperature", "sensors/la+b", "", "sensors/lab/"])
def test_bad_filters_are_refused(bad):
    with pytest.raises(TopicError):
        check_filter(bad)


def test_good_filters():
    for f in ["sensors/#", "sensors/+/temperature", "#", "+/+/+"]:
        assert check_filter(f) == f
