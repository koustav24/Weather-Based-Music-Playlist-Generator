import re
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from . import create_app
from weather_cli import spotify, weather


class WebsiteTest(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.config.update(TESTING=True, CLIENT_ID="a" * 32)
        self.browser = app.test_client()
        self.base = "http://127.0.0.1:5000"
        self.page = self.browser.get("/", base_url=self.base)
        self.assertEqual(self.page.status_code, 200)

    def post(self, path, **data):
        form = re.search(rb'name="form" value="([^"]+)', self.page.data)[1].decode()
        self.last = dict(data, form=form)
        self.page = self.browser.post(path, base_url=self.base, data=self.last)
        if self.page.location == "/":
            self.page = self.browser.get("/", base_url=self.base)
        return self.page

    def preview(self, expected="romantic"):
        with patch.object(weather, "city_options", return_value=[weather.Place("Delhi", 28, 77)]):
            self.assertIn(b"Delhi", self.post("/cities", city="Delhi").data)
        with patch.object(weather, "current_weather", return_value=weather.Weather("Rain", 23, "12:00", "romantic")):
            self.assertIn(b"Romantic", self.post("/weather", place="0").data)
        params = parse_qs(urlsplit(self.post("/connect").location).query)
        self.assertEqual(params["code_challenge_method"], ["S256"])
        with patch.object(spotify, "exchange_code", return_value="test-token") as exchange:
            bad = self.browser.get("/callback?code=x&state=wrong", base_url=self.base)
            self.assertEqual(bad.status_code, 400)
            self.page = self.browser.get("/callback", query_string=dict(code="x", state=params["state"][0]),
                                         base_url=self.base, follow_redirects=True)
            self.assertEqual(spotify.code_challenge(exchange.call_args.args[3]), params["code_challenge"][0])
        track = spotify.Track("spotify:track:" + "a"*22, "Baarish", ("Ash King",))
        with patch.object(spotify, "find_tracks", return_value=[track]) as search:
            self.assertIn(b"Baarish", self.post("/preview").data)
            search.assert_called_once_with("test-token", expected, 8, "IN")

    @patch.object(spotify, "create_private")
    def test_explicit_write_only_once(self, create):
        self.preview()
        create.assert_not_called()
        create.return_value = spotify.Playlist("a"*22, "https://open.spotify.com/playlist/" + "a"*22)
        self.assertIn(b"Open your private playlist", self.post("/create").data)
        duplicate = self.browser.post("/create", data=self.last, base_url=self.base)
        self.assertEqual(duplicate.status_code, 409)
        create.assert_called_once()

    @patch.object(spotify, "create_private")
    def test_partial_failure(self, create):
        self.preview()
        create.side_effect = spotify.PartialPlaylist(spotify.Playlist("x", "https://open.spotify.com/playlist/x"), "Timeout")
        self.assertIn(b"adding tracks was not confirmed", self.post("/create").data)
        self.assertIn(b"Preview tracks before", self.post("/create").data)
        create.assert_called_once()

    def test_invalid_coordinates(self):
        self.assertIn(b"valid latitude", self.post("/weather", lat="nan", lon="0").data)

    def test_mood_survives_location_and_login(self):
        self.post("/mood", mood="cozy")
        self.preview(expected="cozy")
        self.assertIn(b'<option value="cozy" selected>', self.page.data)
        self.assertIn(b"your choice", self.page.data)
        with patch.object(spotify, "create_private", return_value=spotify.Playlist("x", "https://open.spotify.com/playlist/x")) as create:
            self.post("/create")
            self.assertEqual(create.call_args.args[1], "cozy")
        self.post("/mood", mood="weather")
        self.assertIn(b"Romantic</strong> (from the weather)", self.page.data)

    def test_geolocation_and_stale_preview(self):
        self.preview()
        self.post("/mood", mood="peaceful")
        self.assertNotIn(b"Create new private playlist", self.page.data)
        self.assertIn(b"Choose a mood from the list", self.post("/mood", mood="unknown").data)
        with patch.object(weather, "current_weather", return_value=weather.Weather("Clear", 20, "12:00", "cheerful")) as forecast:
            self.post("/weather", lat="28.6", lon="77.2")
            forecast.assert_called_once_with(weather.Place("Your location", 28.6, 77.2))
        self.assertIn(b"Peaceful</strong> (your choice)", self.page.data)
