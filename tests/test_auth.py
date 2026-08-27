from web.auth import is_allowed


def test_is_allowed_matches_case_insensitief():
    assert is_allowed("Pieter@Startel.nl", {"pieter@startel.nl"})


def test_is_allowed_wijst_onbekend_mailadres_af():
    assert not is_allowed("onbekend@example.com", {"pieter@startel.nl"})
