"""End-to-end test of the pipeline using the offline MockHttpClient.

Run with:  python -m pytest   (or simply: python tests/test_pipeline.py)
These tests need no API keys — they exercise the real stage/parsing/dedup code
against canned vendor responses.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from outreach.config import Settings
from outreach.mock_data import MockHttpClient
from outreach.models import normalize_domain
from outreach.pipeline import OutreachPipeline
from outreach import email_copy


def _pipeline():
    settings = Settings(sender_name="Tester", sender_email="me@seed.com")
    return OutreachPipeline(settings, MockHttpClient(), reporter=lambda *_: None)


def test_normalize_domain():
    assert normalize_domain("https://www.Acme.com/about") == "acme.com"
    assert normalize_domain("HTTP://Foo.IO") == "foo.io"


def test_gather_finds_only_decision_makers():
    result = _pipeline().gather("seed.com", max_companies=5, per_company=3)

    assert result.companies, "should source lookalike companies"
    assert "seed.com" not in [c.domain for c in result.companies]  # excludes seed

    titles = " ".join(p.job_title.lower() for p in result.prospects)
    assert "software engineer" not in titles  # noise filtered out
    assert "support specialist" not in titles
    assert all(p.email for p in result.emailable)


def test_prospects_are_deduplicated():
    result = _pipeline().gather("seed.com", max_companies=5, per_company=3)
    keys = [p.dedup_key for p in result.prospects]
    assert len(keys) == len(set(keys)), "no duplicate prospects across companies"


def test_send_marks_prospects_sent():
    pipeline = _pipeline()
    result = pipeline.gather("seed.com", max_companies=3, per_company=2)
    pipeline.send(result.emailable, "seed.com", sandbox=False)
    assert all(p.sent and p.message_id for p in result.emailable)


def test_email_is_personalized():
    result = _pipeline().gather("seed.com", max_companies=2, per_company=2)
    person = result.emailable[0]
    subject, html, text = email_copy.render(person, "seed.com", "Tester")
    assert person.first_name in subject
    assert "seed.com" in text
    assert html.startswith("<p>")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("\nAll tests passed.")
