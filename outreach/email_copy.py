"""The outreach email itself.

The pitch is intentionally short, specific and personalized — first name, their
company, and their seed peer — because a relevant two-line email out-opens a
generic blast every time. Edit ``SUBJECT`` / ``BODY`` to make it yours.
"""

from __future__ import annotations

from .models import Prospect

SUBJECT = "{first_name}, a quick idea for {company}"

BODY = """\
Hi {first_name},

I came across {company} while looking at teams in the same space as {seed} — \
similar size, similar market — and your work as {title} stood out.

We help companies like yours turn a single known customer into a pipeline of \
lookalike accounts automatically, so your team spends time on conversations \
instead of list-building.

Worth a 15-minute call next week to see if it's a fit?

Best,
{sender}
"""


def _company_label(prospect: Prospect) -> str:
    return prospect.company_name or prospect.company_domain


def render(prospect: Prospect, seed_domain: str, sender_name: str) -> tuple[str, str, str]:
    """Return ``(subject, html_content, text_content)`` for one prospect."""
    fields = {
        "first_name": prospect.first_name or "there",
        "company": _company_label(prospect),
        "seed": seed_domain,
        "title": prospect.job_title or "a leader there",
        "sender": sender_name,
    }
    subject = SUBJECT.format(**fields)
    text = BODY.format(**fields)
    html = "<p>" + text.replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
    return subject, html, text
