from urllib.parse import parse_qs, urlparse

from toot import api
from toot.config import App


def test_get_browser_login_url():
    app = App("example.com", "https://example.com", "client-id", "client-secret")
    url = urlparse(api.get_browser_login_url(app))

    # The Mastodon API documents the path without a trailing slash
    assert url.scheme == "https"
    assert url.netloc == "example.com"
    assert url.path == "/oauth/authorize"
    assert parse_qs(url.query)["client_id"] == ["client-id"]
