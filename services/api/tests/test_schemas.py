import pytest
from pydantic import ValidationError

from app.schemas import CompanyInput


@pytest.mark.parametrize(("value", "expected"), [
    (" HTTPS://WWW.Example.COM./products ", "example.com"),
    ("https://www.bücher.example", "xn--bcher-kva.example"),
    ("", None),
])
def test_domain_normalization(value, expected):
    assert CompanyInput(name="  Test  ", domain=value).domain == expected


@pytest.mark.parametrize("value", ["example", "192.0.2.1", "ftp://example.com", "https://user@example.com"])
def test_invalid_domain(value):
    with pytest.raises(ValidationError):
        CompanyInput(name="Test", domain=value)
