from ai_kiwoom_gateway.capture.sanitizer import sanitize_request_context


def test_sanitizer_is_allowlist_based_and_removes_secrets() -> None:
    result = sanitize_request_context(
        {
            "invsr": "6",
            "mrkt_tp": "001",
            "authorization": "Bearer SECRET",
            "APP_SECRET": "SECRET",
            "unexpected": "drop-me",
        },
        allowed_keys=("invsr", "mrkt_tp"),
    )
    assert result == {"invsr": "6", "mrkt_tp": "001"}
