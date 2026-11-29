"""Single-process, loopback weather playlist website."""
import os
import re
from secrets import token_urlsafe
from time import monotonic
from urllib.parse import urlencode

from flask import Flask, abort, g, redirect, render_template, request, session, url_for

from weather_cli import spotify, weather
from weather_cli.transport import AppError


def create_app(*, hosted_domain=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=token_urlsafe(48), SESSION_COOKIE_NAME="weather_mix",
                      SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=8192,
                      TRUSTED_HOSTS=["127.0.0.1"], CLIENT_ID=os.getenv("SPOTIFY_CLIENT_ID", ""))
    visitors = {}
    uri = spotify.redirect_uri(5000)

    callback_host = "127.0.0.1:5000"
    if hosted_domain is not None:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com", hosted_domain):
            raise ValueError("Expected a Render service hostname")
        callback_host = hosted_domain
        uri = f"https://{hosted_domain}/callback"
        app.config.update(TRUSTED_HOSTS=[hosted_domain], SESSION_COOKIE_SECURE=True)

    @app.before_request
    def load_visitor():
        if request.endpoint in {"static", "health"}:
            return
        now = monotonic()
        for key in list(visitors):
            if visitors[key]["until"] <= now:
                del visitors[key]
        key = session.get("visitor")
        if key not in visitors:
            if len(visitors) >= 128:
                visitors.pop(next(iter(visitors)))
            key = session["visitor"] = token_urlsafe(32)
            visitors[key] = dict(form=token_urlsafe(32), places=[], tracks=[], preference="weather")
        g.v = visitors[key]
        g.v["until"] = now + (1200 if hosted_domain else 3600)
        if request.method == "POST":
            if request.form.get("form") != g.v["form"]:
                abort(409, "This form has expired. Return to the home page and try again.")
            g.v["form"] = token_urlsafe(32)
            g.v.pop("message", None)

    @app.after_request
    def private_page(response):
        response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        return response

    def home():
        return redirect(url_for("index"), code=303)

    @app.errorhandler(AppError)
    def provider_error(error):
        g.v["message"] = str(error)
        return home()

    def active_mood():
        if g.v["preference"] != "weather":
            return g.v["preference"]
        return g.v["weather"].mood if g.v.get("weather") else None

    @app.post("/mood")
    def set_mood():
        choice = request.form.get("mood")
        if choice != "weather" and choice not in spotify.MOOD_SEEDS:
            raise AppError("Choose a mood from the list.")
        if choice != g.v["preference"]:
            g.v.update(preference=choice, tracks=[], playlist=None)
        return home()

    @app.get("/healthz")
    def health():
        return "ok\n"

    @app.get("/")
    def index():
        return render_template("home.html", v=g.v, moods=sorted(spotify.MOOD_SEEDS), active_mood=active_mood(), configured=bool(app.config["CLIENT_ID"]))

    @app.post("/cities")
    def cities():
        city = request.form.get("city", "").strip()
        g.v.update(places=[], tracks=[], weather=None, playlist=None)
        if not 1 <= len(city) <= 120:
            raise AppError("Enter a city of up to 120 characters.")
        g.v["places"] = weather.city_options(city)
        return home()

    @app.post("/weather")
    def forecast():
        g.v.update(tracks=[], weather=None, playlist=None)
        try:
            if "place" in request.form:
                idx = int(request.form["place"])
                if idx < 0:
                    raise ValueError
                place = g.v["places"][idx]
            else:
                place = weather.coordinates(float(request.form["lat"]), float(request.form["lon"]), "Your location")
        except (ValueError, KeyError, IndexError):
            raise AppError("Select a location or search for a city.") from None
        g.v.update(weather=weather.current_weather(place), label=place.label, places=[])
        return home()

    @app.post("/connect")
    def connect():
        client = app.config["CLIENT_ID"]
        if not spotify.CLIENT_ID.fullmatch(client):
            raise AppError("Set SPOTIFY_CLIENT_ID to your public client ID and restart the app.")
        state, verifier = token_urlsafe(32), token_urlsafe(64)
        g.v["oauth"] = (state, verifier, monotonic() + 300)
        params = dict(response_type="code", client_id=client, redirect_uri=uri, state=state,
                      code_challenge_method="S256", code_challenge=spotify.code_challenge(verifier),
                      scope=spotify.PRIVATE_SCOPE)
        return redirect(spotify.ACCOUNTS + "/authorize?" + urlencode(params), code=303)

    @app.get("/callback")
    def callback():
        pending = g.v.get("oauth")
        if not pending or monotonic() >= pending[2]:
            raise AppError("Connection expired. Connect to Spotify again.")
        _, code, done = spotify.callback_result(request.full_path, request.host, callback_host, pending[0])
        if not done:
            abort(400)
        del g.v["oauth"]
        if not code:
            raise AppError("Spotify connection declined.")
        g.v["token"] = spotify.exchange_code(app.config["CLIENT_ID"], uri, code, pending[1], allow_write=True)
        g.v.update(tracks=[], playlist=None)
        return home()

    @app.post("/preview")
    def preview():
        g.v.update(tracks=[], playlist=None)
        if not g.v.get("token") or not g.v.get("weather"):
            raise AppError("Choose a location and connect to Spotify first.")
        g.v["tracks"] = spotify.find_tracks(g.v["token"], active_mood(), 8, "IN")
        if not g.v["tracks"]:
            raise AppError("Spotify returned no matching tracks.")
        return home()

    @app.post("/create")
    def create():
        tracks = g.v.pop("tracks", [])
        if not tracks:
            raise AppError("Preview tracks before creating a playlist.")
        try:
            g.v["playlist"] = spotify.create_private(g.v["token"], active_mood(), tracks)
        except spotify.PartialPlaylist as error:
            g.v["playlist"] = error.playlist
            raise
        return home()

    return app
