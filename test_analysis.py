import analyze


def test_quote_exists_on_reported_page():
    pages = [
        {"page": 1, "text": "Payment shall be made within 30 days."}
    ]

    finding = analyze.RiskFinding(
        found=True,
        severity="high",
        quote="Payment shall be made within 30 days.",
        page=1,
        explanation="Test finding",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is True

    assert finding.page == 1

def test_quote_matches_after_whitespace_normalization():
    pages = [
        {"page": 1, "text": "Payment shall be made\n\nwithin    30 days."}
    ]

    finding = analyze.RiskFinding(
        found=True,
        severity="high",
        quote="Payment shall be made within 30 days.",
        page=1,
        explanation="Test finding",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is True

    assert finding.page == 1

def test_fabricated_quote_is_rejected():
    pages = [
        {"page": 1, "text": "Payment shall be made within 30 days."}
    ]

    finding = analyze.RiskFinding(
        found=True,
        severity="high",
        quote="The agreement contains an automatic renewal clause.",
        page=1,
        explanation="Test finding",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is False

def test_quote_found_on_different_page_corrects_page_number():
    pages = [
        {"page": 1, "text": "This page contains general conditions."},
        {"page": 2, "text": "Payment shall be made within 30 days."},
    ]

    finding = analyze.RiskFinding(
        found=True,
        severity="high",
        quote="Payment shall be made within 30 days.",
        page=1,
        explanation="Test finding",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is True

    assert finding.page == 2

def test_empty_quote_is_rejected():
    pages = [
        {"page": 1, "text": "Payment shall be made within 30 days."}
    ]

    finding = analyze.RiskFinding(
        found=True,
        severity="high",
        quote="   ",
        page=1,
        explanation="Test finding",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is False

def test_not_found_finding_skips_quote_verification():
    pages = [
        {"page": 1, "text": "Payment shall be made within 30 days."}
    ]

    finding = analyze.RiskFinding(
        found=False,
        severity="none",
        quote="This text does not exist.",
        page=1,
        explanation="No risk found",
    )

    result = analyze.verify_quote(pages, finding)

    assert result is True
