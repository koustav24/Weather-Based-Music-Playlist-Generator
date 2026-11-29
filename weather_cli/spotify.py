"""Spotify public-client OAuth PKCE and 2026-compatible playlist endpoint calls."""
from base64 import urlsafe_b64encode
from dataclasses import dataclass
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
from secrets import compare_digest, token_urlsafe
from time import monotonic
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from .transport import AppError, ProviderError, request_json

API = "https://api.spotify.com/v1"
ACCOUNTS = "https://accounts.spotify.com"
LOOPBACK = "127.0.0.1"
CALLBACK = "/callback"
CALLBACK_WAIT = 180
PRIVATE_SCOPE = "playlist-modify-private"
SPOTIFY_ID = re.compile(r"[a-zA-Z0-9]{22}")
CLIENT_ID = re.compile(r"[a-fA-F0-9]{32}")
TRACK_URI = re.compile(r"spotify:track:[a-zA-Z0-9]{22}")

# Exact Hindi/Bollywood seed queries first; catalogue availability varies by account.
MOOD_SEEDS = {
    "cheerful": (("Ilahi", "Arijit Singh"), ("Gallan Goodiyaan", "Yashita Sharma"), ("Aaj Ki Party", "Mika Singh"), ("Kar Gayi Chull", "Badshah")),
    "pleasant": (("Iktara", "Kavita Seth"), ("Kho Gaye Hum Kahan", "Jasleen Royal"), ("Love You Zindagi", "Jasleen Royal"), ("Sham", "Amit Trivedi")),
    "thoughtful": (("Safarnama", "Lucky Ali"), ("Phir Le Aya Dil", "Arijit Singh"), ("Aahatein", "Agnee"), ("Shaam", "Amit Trivedi")),
    "melancholic": (("Agar Tum Saath Ho", "Alka Yagnik"), ("Channa Mereya", "Arijit Singh"), ("Kabira", "Rekha Bhardwaj"), ("Jiyein Kyun", "Papon")),
    "romantic": (("Baarish", "Ash King"), ("Tum Se Hi", "Mohit Chauhan"), ("Zara Zara", "Bombay Jayashri"), ("Rim Jhim Gire Sawan", "Kishore Kumar")),
    "emotional": (("Agar Tum Saath Ho", "Alka Yagnik"), ("Baarish", "Mohammed Irfan"), ("O Re Piya", "Rahat Fateh Ali Khan"), ("Phir Le Aya Dil", "Arijit Singh")),
    "dramatic": (("Deva Shree Ganesha", "Ajay Gogavale"), ("Nadaan Parindey", "A.R. Rahman"), ("Zinda", "Siddharth Mahadevan"), ("Kar Har Maidaan Fateh", "Sukhwinder Singh")),
    "intense": (("Sadda Haq", "Mohit Chauhan"), ("Zinda", "Siddharth Mahadevan"), ("Bhaag Milkha Bhaag", "Siddharth Mahadevan"), ("Chak Lein De", "Kailash Kher")),
    "serene": (("Iktara", "Kavita Seth"), ("Saibo", "Shreya Ghoshal"), ("Jashn-E-Bahaaraa", "Javed Ali"), ("Tu Bin Bataye", "A.R. Rahman")),
    "peaceful": (("Kun Faya Kun", "A.R. Rahman"), ("Khwaja Mere Khwaja", "A.R. Rahman"), ("Arziyan", "Javed Ali"), ("O Re Piya", "Rahat Fateh Ali Khan")),
    "mysterious": (("Gumnaam Hai Koi", "Lata Mangeshkar"), ("Aayega Aanewala", "Lata Mangeshkar"), ("Kahin Deep Jale Kahin Dil", "Lata Mangeshkar"), ("Muskaanein Jhooti Hai", "Suman Sridhar")),
    "summer": (("Sooraj Ki Baahon Mein", "Dominique Cerejo"), ("Ude Dil Befikre", "Benny Dayal"), ("Badtameez Dil", "Benny Dayal"), ("Ilahi", "Arijit Singh")),
    "cozy": (("Saibo", "Shreya Ghoshal"), ("Iktara", "Kavita Seth"), ("Chaand Baaliyan", "Aditya A"), ("Kasoor", "Prateek Kuhad")),
    "general": (("Ilahi", "Arijit Singh"), ("Tum Se Hi", "Mohit Chauhan"), ("Iktara", "Kavita Seth"), ("Kabira", "Arijit Singh")),
}
ARTISTS = {
    "arijit singh", "shreya ghoshal", "sonu nigam", "neha kakkar", "badshah", "atif aslam",
    "a r rahman", "lata mangeshkar", "kishore kumar", "mohammed rafi", "kumar sanu",
    "alka yagnik", "udit narayan", "jubin nautiyal", "vishal dadlani", "shaan", "kk", "pritam",
    "amit trivedi", "sunidhi chauhan", "armaan malik", "darshan raval", "shilpa rao", "mohit chauhan",
    "prateek kuhad", "jasleen royal", "rahat fateh ali khan", "kavita seth", "javed ali",
}
HINDI_WORDS = {"hindi", "bollywood", "desi", "dil", "pyaar", "ishq", "sanam", "tum", "tera", "mera", "jaan", "baarish"}


@dataclass(frozen=True)
class Track:
    uri: str
    name: str
    artists: tuple[str, ...]


@dataclass(frozen=True)
class Playlist:
    id: str
    url: str


class PartialPlaylist(AppError):
    def __init__(self, playlist: Playlist, detail: str):
        super().__init__(f"Private playlist created, but adding tracks was not confirmed: {playlist.url}\n{detail}\nCheck the playlist in Spotify before retrying; no automatic retry was attempted.")
        self.playlist = playlist


def redirect_uri(port: int) -> str:
    return f"http://{LOOPBACK}:{port}{CALLBACK}"


def code_challenge(verifier: str) -> str:
    return urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")


def callback_result(target: str, host: str | None, expected_host: str, state: str) -> tuple[int, str | None, bool]:
    try:
        url = urlsplit(target)
        values = parse_qs(url.query, max_num_fields=10)
        received = values.get("state", [])
        if host != expected_host or url.scheme or url.netloc or url.path != CALLBACK:
            return 404, None, False
        if len(received) != 1 or not received[0].isascii() or not compare_digest(received[0], state):
            return 400, None, False
        if "error" in values:
            return 200, None, True
        codes = values.get("code", [])
        if len(codes) == 1 and 0 < len(codes[0]) <= 2048:
            return 200, codes[0], True
    except ValueError:
        pass
    return 400, None, False


class CallbackServer(HTTPServer):
    allow_reuse_address = False
    timeout = 0.5

    def handle_error(self, request, client_address):
        # Invalid/disconnected local clients must not log callback data.
        pass

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2)
        return connection, address


def authorize(client_id: str, port: int, *, allow_write: bool) -> str:
    if not CLIENT_ID.fullmatch(client_id):
        raise AppError("Enter a Spotify app client ID (32 hexadecimal characters), not a client secret.")
    state, verifier = token_urlsafe(32), token_urlsafe(64)
    callback: dict[str, str | bool | None] = {"done": False, "code": None}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            # Standard HTTP logging would leak the one-time authorization code.
            pass

        def do_GET(self):
            status, code, done = callback_result(self.path, self.headers.get("Host"), f"{LOOPBACK}:{port}", state)
            if done:
                callback.update(done=True, code=code)
            message = (b"Spotify connected. Return to the terminal." if code
                       else b"Spotify not connected. Return to the terminal." if done else b"Invalid callback.")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(message)))
            self.end_headers()
            self.wfile.write(message)

    try:
        server = CallbackServer((LOOPBACK, port), Handler)
    except OSError:
        raise AppError(f"Could not bind {LOOPBACK}:{port}. Close the app using that port or register and use a different --port.") from None
    uri = redirect_uri(port)
    params = {
        "client_id": client_id, "response_type": "code", "redirect_uri": uri, "state": state,
        "code_challenge_method": "S256", "code_challenge": code_challenge(verifier),
    }
    if allow_write:
        params["scope"] = PRIVATE_SCOPE
    link = ACCOUNTS + "/authorize?" + urlencode(params)
    with server:
        print("Approve the connection on the Spotify website. No password, OTP or client secret goes into this terminal.")
        # Print the authorize URL only if the browser cannot be opened. It contains
        # a public client ID and PKCE challenge, not a code, verifier or token.
        try:
            opened = webbrowser.open(link)
        except (webbrowser.Error, OSError):
            opened = False
        if not opened:
            print("Open this Spotify authorization link in a browser on this computer:")
            print(link)
        deadline = monotonic() + CALLBACK_WAIT
        while not callback["done"] and monotonic() < deadline:
            server.handle_request()
    if not callback["done"]:
        raise AppError("Spotify authorization timed out. Check the exact redirect URI and try again.")
    code = callback["code"]
    if not isinstance(code, str):
        raise AppError("Spotify authorization was declined; nothing was created.")
    return exchange_code(client_id, uri, code, verifier, allow_write=allow_write)


def exchange_code(client_id: str, uri: str, code: str, verifier: str, *, allow_write: bool) -> str:
    response = request_json(ACCOUNTS + "/api/token", body=urlencode({
        "client_id": client_id, "grant_type": "authorization_code",
        "code": code, "redirect_uri": uri, "code_verifier": verifier,
    }).encode("ascii"), content_type="application/x-www-form-urlencoded")
    token = response.get("access_token")
    if not isinstance(token, str) or not token or "\n" in token or "\r" in token or token.strip() != token:
        raise AppError("Spotify did not return a usable access token.")
    if allow_write and PRIVATE_SCOPE not in str(response.get("scope", "")).split():
        raise AppError("Spotify did not grant the private playlist permission.")
    return token


def _words(s: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", s.casefold()))


def _decode_track(item: object) -> Track | None:
    if not isinstance(item, dict) or item.get("is_playable") is False or item.get("is_local") is True or item.get("restrictions"):
        return None
    uri, name, artists = (item.get(k) for k in ("uri", "name", "artists"))
    if not isinstance(uri, str) or not TRACK_URI.fullmatch(uri) or not isinstance(name, str) or not name or not isinstance(artists, list):
        return None
    names = tuple(a["name"] for a in artists if isinstance(a, dict) and isinstance(a.get("name"), str) and a["name"])
    return Track(uri, name, names) if names else None


def _search(token: str, query: str, market: str, limit: int = 10) -> list[Track]:
    payload = request_json(API + "/search?" + urlencode({
        "q": query, "type": "track", "limit": min(10, max(1, limit)), "market": market,
    }), token=token)
    envelope = payload.get("tracks")
    if not isinstance(envelope, dict) or not isinstance(envelope.get("items"), list):
        raise AppError("Spotify returned an unexpected search response; nothing was created.")
    return [track for item in envelope["items"] if (track := _decode_track(item))]


def find_tracks(token: str, mood: str, count: int, market: str) -> list[Track]:
    seeds = MOOD_SEEDS.get(mood, MOOD_SEEDS["general"])
    chosen: dict[str, Track] = {}
    recording_names: set[tuple[str, str]] = set()

    def add(track: Track):
        name_key = (_words(track.name), _words(track.artists[0]))
        if name_key not in recording_names:
            recording_names.add(name_key)
            chosen.setdefault(track.uri, track)

    for title, artist in seeds:
        for track in _search(token, f"track:{title} artist:{artist}", market, 5):
            if (_words(title) in _words(track.name)) and any(_words(artist) == _words(a) for a in track.artists):
                add(track)
                break
        if len(chosen) >= count:
            return list(chosen.values())[:count]

    for artist in dict.fromkeys(artist for _, artist in seeds):
        for track in _search(token, f"artist:{artist}", market):
            if any(_words(a) == _words(artist) for a in track.artists):
                add(track)
        if len(chosen) >= count:
            return list(chosen.values())[:count]

    if len(chosen) < count:
        for track in _search(token, "Hindi Bollywood " + mood, market):
            if any(_words(a) in ARTISTS for a in track.artists) or HINDI_WORDS.intersection(_words(track.name).split()):
                add(track)
    return list(chosen.values())[:count]


def create_private(token: str, mood: str, tracks: list[Track]) -> Playlist:
    uris = list(dict.fromkeys(track.uri for track in tracks))
    if not 1 <= len(uris) <= 100 or not all(TRACK_URI.fullmatch(uri) for uri in uris):
        raise AppError("Expected 1–100 valid tracks from the preview; nothing was created.")
    try:
        result = request_json(API + "/me/playlists", token=token, body=json.dumps({
            "name": f"Weather Mix: {mood.title()}",
            "description": "Hindi and Bollywood selections matched to a weather mood.",
            "public": False,
            "collaborative": False,
        }).encode("utf-8"))
    except ProviderError as exc:
        if exc.code < 500:
            raise
        raise AppError(f"Spotify did not confirm playlist creation: {exc} Check Your Library before trying again.") from None
    except AppError as exc:
        raise AppError(f"Spotify did not confirm playlist creation: {exc} Check Your Library before trying again.") from None
    playlist_id = result.get("id")
    if not isinstance(playlist_id, str) or not SPOTIFY_ID.fullmatch(playlist_id):
        raise AppError("Spotify did not confirm the new playlist ID. Check Your Library before trying again.")
    playlist = Playlist(playlist_id, "https://open.spotify.com/playlist/" + playlist_id)
    try:
        result = request_json(API + "/playlists/" + playlist.id + "/items", token=token, body=json.dumps({"uris": uris}).encode("utf-8"))
        if not isinstance(result.get("snapshot_id"), str) or not result["snapshot_id"]:
            raise AppError("Spotify did not return an update receipt.")
    except AppError as exc:
        raise PartialPlaylist(playlist, str(exc)) from None
    except KeyboardInterrupt:
        raise PartialPlaylist(playlist, "Interrupted before Spotify confirmed the track update.") from None
    return playlist
