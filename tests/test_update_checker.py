from core.update_checker import _parse_version, fetch_latest_release, is_newer


def test_parse_version_basic():
    assert _parse_version("v1.2.3") == (1, 2, 3)
    assert _parse_version("2.0") == (2, 0, 0)
    assert _parse_version("3") == (3, 0, 0)


def test_parse_version_handles_garbage():
    assert _parse_version("garbage") == (0, 0, 0)
    assert _parse_version("") == (0, 0, 0)
    assert _parse_version(None) == (0, 0, 0)


def test_is_newer():
    assert is_newer("v2.0.0", "1.5.0") is True
    assert is_newer("1.0.1", "1.0.0") is True
    assert is_newer("v2.1", "2.0.9") is True
    assert is_newer("1.0.0", "1.0.0") is False
    assert is_newer("1.0.0", "1.0.1") is False


def test_is_newer_never_raises_on_garbage():
    assert is_newer("not-a-version", "also-not-one") is False


def test_fetch_latest_release_with_no_repo_configured():
    assert fetch_latest_release(None) is None
    assert fetch_latest_release("") is None


def test_fetch_latest_release_nonexistent_repo_returns_none():
    # Deliberately hits the network against a repo that shouldn't exist,
    # to confirm failures degrade to None rather than raising. Kept as a
    # single, cheap negative-path check rather than asserting on a real
    # repo's actual latest version (which would make this test flaky).
    result = fetch_latest_release("this-should-not-exist-abcxyz-99999/nope")
    assert result is None
