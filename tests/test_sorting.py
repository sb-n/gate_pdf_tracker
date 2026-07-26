from core.sorting import question_sort_key, topic_sort_key


def test_topic_sort_key_numeric_not_alphabetic():
    # alphabetic sort would put "1.10" before "1.2" -- numeric shouldn't
    topics = ["1.10 Foo", "1.2 Bar", "1.1 Baz"]
    assert sorted(topics, key=topic_sort_key) == ["1.1 Baz", "1.2 Bar", "1.10 Foo"]


def test_question_sort_key_numeric_not_alphabetic():
    qnums = ["1.3.21", "1.3.4", "1.3.2"]
    assert sorted(qnums, key=question_sort_key) == ["1.3.2", "1.3.4", "1.3.21"]


def test_topic_sort_key_malformed_input_does_not_raise():
    assert topic_sort_key("garbage") == (9999,)


def test_question_sort_key_malformed_input_does_not_raise():
    assert question_sort_key("garbage") == (9999,)
