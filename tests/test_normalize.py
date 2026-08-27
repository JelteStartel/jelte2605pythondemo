from fetcher.normalize import normalize_url


def test_lowercases_host():
    assert normalize_url("https://Startel.NL/kennisbank/foo") == "https://startel.nl/kennisbank/foo"


def test_strips_querystring():
    assert normalize_url("https://startel.nl/kennisbank/foo?utm_source=x") == "https://startel.nl/kennisbank/foo"


def test_strips_trailing_slash():
    assert normalize_url("https://startel.nl/kennisbank/foo/") == "https://startel.nl/kennisbank/foo"


def test_keeps_root_slash():
    assert normalize_url("https://startel.nl/") == "https://startel.nl/"
    assert normalize_url("https://startel.nl") == "https://startel.nl/"


def test_strips_fragment():
    assert normalize_url("https://startel.nl/kennisbank/foo#section") == "https://startel.nl/kennisbank/foo"


def test_equivalent_urls_normalize_identically():
    variants = [
        "https://Startel.nl/kennisbank/foo/?utm_source=nieuwsbrief",
        "https://startel.nl/kennisbank/foo",
        "https://STARTEL.NL/kennisbank/foo/#top",
    ]
    normalized = {normalize_url(v) for v in variants}
    assert normalized == {"https://startel.nl/kennisbank/foo"}
