RULE_VERSION = "website-1"
URL_VERSION = "url-1"
TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "gclid", "fbclid", "msclkid",
})
PLATFORMS = {
    "business_directory": ("kompass.com", "europages.com", "directory.fixture.invalid"),
    "marketplace": ("alibaba.com", "amazon.com", "marketplace.fixture.invalid"),
    "social_platform": ("linkedin.com", "facebook.com", "social.fixture.invalid"),
    "news_media": ("reuters.com", "bbc.co.uk", "news.fixture.invalid"),
    "government": ("gov.uk", "usa.gov", "government.fixture.invalid"),
    "other": ("wikipedia.org",),
}
WEBSITE_TYPES = ("official_candidate", *PLATFORMS, "unknown")
