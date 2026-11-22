from base64 import urlsafe_b64encode
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True)
class Submission:
    operation_id: UUID
    sender: str
    recipient: str
    subject: str
    body: str


@dataclass(frozen=True)
class Receipt:
    status: Literal["provider_accepted", "submission_failed", "outcome_unknown", "rate_limited"]
    message_id: str | None = None
    error: str | None = None
    retry_after: int = 0


class EmailProvider(Protocol):
    def submit(self, message: Submission) -> Receipt: ...


class MockEmailProvider:
    def __init__(self, scenario="accept"):
        self.scenario = scenario

    def submit(self, message):
        if self.scenario == "rate_limited":
            return Receipt("rate_limited", error="mock_429", retry_after=10)
        if self.scenario == "rejected":
            return Receipt("submission_failed", error="mock_not_submitted")
        if self.scenario in ("timeout", "server_error"):
            return Receipt("outcome_unknown", error="mock_" + self.scenario)
        return Receipt("provider_accepted", "mock:" + str(message.operation_id))


class DisabledEmailProvider:
    def submit(self, _message):
        return Receipt("submission_failed", error="live_provider_disabled")


class GmailEmailProvider(DisabledEmailProvider):
    @staticmethod
    def build_request(message: Submission) -> dict:
        mail = EmailMessage()
        mail["From"], mail["To"], mail["Subject"] = message.sender, message.recipient, message.subject
        mail.set_content(message.body)
        return {"raw": urlsafe_b64encode(mail.as_bytes()).decode("ascii")}


class MicrosoftGraphEmailProvider(DisabledEmailProvider):
    @staticmethod
    def build_request(message: Submission) -> dict:
        return {"message": {"subject": message.subject, "body": {"contentType": "Text", "content": message.body},
                            "toRecipients": [{"emailAddress": {"address": message.recipient}}]}}
