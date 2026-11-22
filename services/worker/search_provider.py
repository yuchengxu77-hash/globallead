from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class SearchInput:
    product_keyword: str
    target_countries: tuple[str, ...]
    target_customer_types: tuple[str, ...]


@dataclass(frozen=True)
class ProviderCandidate:
    website_url: str
    normalized_host: str
    company_name: str | None


class SearchProvider(Protocol):
    def estimate(self, request: SearchInput) -> Decimal:
        """Return a local, side-effect-free upper bound on the operation cost."""
        ...

    def search(self, request: SearchInput, operation_id: UUID) -> tuple[ProviderCandidate, ...]:
        """Run one bounded search operation for a durable attempt ID."""
        ...


class TemporarySearchError(Exception):
    """The stage may be retried within its attempt limit."""


class FixtureProvider:
    def estimate(self, request: SearchInput) -> Decimal:
        return Decimal("0")

    def search(self, request: SearchInput, operation_id: UUID) -> tuple[ProviderCandidate, ...]:
        return (ProviderCandidate(
            website_url="https://globallead-fixture.invalid/",
            normalized_host="globallead-fixture.invalid",
            company_name="GlobalLead 测试候选",
        ),)
