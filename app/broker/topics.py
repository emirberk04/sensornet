"""Topic names and topic filters.

A topic is a path like  sensors/lab/temperature.
A filter is what a subscriber asks for. It can use two wildcards:
  +   matches exactly one level      sensors/+/temperature
  #   matches all remaining levels   sensors/lab/#   (only as the last level)
"""
import re

MAX_LENGTH = 120
MAX_LEVELS = 8
LEVEL = re.compile(r"^[a-z0-9_-]{1,32}$")


class TopicError(ValueError):
    """Raised when a topic or a filter is not written correctly."""


def check_topic(topic: str) -> str:
    """A topic used for publishing. No wildcards are allowed here."""
    _check_basic(topic)
    for level in topic.split("/"):
        if level in ("+", "#"):
            raise TopicError("wildcards (+ or #) can not be used when publishing")
        if not LEVEL.match(level):
            raise TopicError(f"bad topic level '{level}': use a-z, 0-9, _ or - (max 32 characters)")
    return topic


def check_filter(topic_filter: str) -> str:
    """A filter used for subscribing. + and # are allowed, # only at the end."""
    _check_basic(topic_filter)
    levels = topic_filter.split("/")
    for i, level in enumerate(levels):
        if level == "#":
            if i != len(levels) - 1:
                raise TopicError("# can only be the last level of a filter")
        elif level == "+":
            continue
        elif not LEVEL.match(level):
            raise TopicError(f"bad filter level '{level}': use a-z, 0-9, _, -, + or #")
    return topic_filter


def matches(topic_filter: str, topic: str) -> bool:
    """True if a message on `topic` should go to a subscriber of `topic_filter`."""
    f_levels = topic_filter.split("/")
    t_levels = topic.split("/")
    for i, f in enumerate(f_levels):
        if f == "#":
            return True
        if i >= len(t_levels):
            return False
        if f != "+" and f != t_levels[i]:
            return False
    return len(f_levels) == len(t_levels)


def _check_basic(text: str) -> None:
    if not isinstance(text, str) or not text:
        raise TopicError("topic can not be empty")
    if len(text) > MAX_LENGTH:
        raise TopicError(f"topic is too long (max {MAX_LENGTH} characters)")
    if text.startswith("/") or text.endswith("/") or "//" in text:
        raise TopicError("topic can not start or end with / or have an empty level")
    if len(text.split("/")) > MAX_LEVELS:
        raise TopicError(f"topic has too many levels (max {MAX_LEVELS})")
