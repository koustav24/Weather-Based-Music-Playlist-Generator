"""Small, bounded HTTP transport with redacted provider errors."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

TIMEOUT = 12
MAX_BYTES = 2 * 1024 * 1024


class AppError(Exception):
    """Safe message for a user; never includes request data or provider response bodies."""


class ProviderError(AppError):
    def __init__(self, provider: str, code: int, retry_after: str | None = None):
        self.code = code
        if provider == "Spotify" and code == 401:
            detail = "Authentication expired or the Spotify app configuration is invalid. Reconnect and check the client ID and redirect."
        elif provider == "Spotify" and code == 403:
            detail = "Access denied. Check the app owner's Spotify Premium, authorized users, and private playlist permission."
        elif code == 429:
            detail = f"Rate limited. Try again in {int(retry_after)} seconds." if retry_after and retry_after.isascii() and retry_after.isdigit() and len(retry_after) < 10 else "Rate limited. Try again later."
        else:
            detail = "The service rejected the request."
        super().__init__(f"{provider} HTTP {code}: {detail}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(url: str, *, token: str | None = None, body: bytes | None = None,
                 content_type: str = "application/json") -> dict:
    host = urlsplit(url).hostname
    provider = "Spotify" if host in ("api.spotify.com", "accounts.spotify.com") else "Open-Meteo"
    request = Request(url, data=body, headers={"Accept": "application/json", "User-Agent": "weather-playlist-cli/1.0"})
    if token:
        request.add_header("Authorization", "Bearer " + token)
    if body is not None:
        request.add_header("Content-Type", content_type)
    try:
        # Spotify bearer tokens and PKCE exchanges never follow redirects.
        open_request = build_opener(NoRedirect()).open if provider == "Spotify" else urlopen
        with open_request(request, timeout=TIMEOUT) as response:
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise AppError(f"{provider} response was unexpectedly large.")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError
            return result
    except HTTPError as e:
        raise ProviderError(provider, e.code, e.headers.get("Retry-After")) from None
    except (URLError, TimeoutError, OSError):
        raise AppError(f"Could not reach {provider} or the request timed out.") from None
    except (ValueError, UnicodeError):
        raise AppError(f"{provider} returned an unreadable response.") from None
