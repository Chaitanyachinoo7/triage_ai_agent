from pydantic import ValidationError

from app.models import TicketText, TriageRequest


def test_triage_request_requires_one_of() -> None:
    try:
        TriageRequest()
        assert False
    except ValidationError:
        pass

    try:
        TriageRequest(jira_key="ABC-1", ticket=TicketText(subject="s", body="b"))
        assert False
    except ValidationError:
        pass

    req = TriageRequest(ticket=TicketText(subject="s", body="b"))
    assert req.ticket is not None

