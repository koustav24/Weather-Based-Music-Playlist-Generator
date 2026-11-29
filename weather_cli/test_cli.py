"""Regression tests; all network and playlist mutations are mocked."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from weather_cli import __main__ as cli
from weather_cli import spotify, weather
from weather_cli.transport import AppError, ProviderError

CLIENT_ID = "0" * 32
TRACK_ID = "1" * 22
PLAYLIST_ID = "2" * 22
A_TRACK = spotify.Track("spotify:track:" + TRACK_ID, "Tum Se Hi", ("Mohit Chauhan",))
PAYLOAD = {"uri": A_TRACK.uri, "name": A_TRACK.name, "artists": [{"name": A_TRACK.artists[0]}]}


class WeatherTests(unittest.TestCase):
    def test_moods_keep_rain_over_heat_and_support_temperature(self):
        self.assertEqual(weather.mood_for(0, 23), ("Clear sky", "cheerful"))
        self.assertEqual(weather.mood_for(0, 35)[1], "summer")
        self.assertEqual(weather.mood_for(1, 4)[1], "cozy")
        self.assertEqual(weather.mood_for(61, 35)[1], "romantic")
        self.assertEqual(weather.mood_for(95, 7)[1], "intense")

    @patch("weather_cli.weather.request_json")
    def test_selected_location_only(self, fetch):
        fetch.side_effect = [
            {"results": [{"name": "Delhi", "admin1": "Delhi", "country": "India", "latitude": 28.6, "longitude": 77.2}]},
            {"current": {"time": "2026-11-30T12:00", "weather_code": 2, "temperature_2m": 24}},
        ]
        place = weather.city_options("New Delhi", "IN")[0]
        self.assertEqual(place.label, "Delhi, India")
        result = weather.current_weather(place)
        self.assertEqual(result.mood, "thoughtful")
        geocode, forecast = [urlsplit(c.args[0]) for c in fetch.call_args_list]
        self.assertEqual(parse_qs(geocode.query)["countryCode"], ["IN"])
        self.assertEqual(parse_qs(forecast.query)["latitude"], ["28.6"])
        self.assertEqual(parse_qs(forecast.query)["longitude"], ["77.2"])

    @patch("weather_cli.weather.request_json", return_value={})
    def test_incomplete_weather_fails_closed(self, _):
        with self.assertRaises(AppError):
            weather.current_weather(weather.coordinates(12, 20))
        for pair in [(float("nan"), 20), (92, 20), (12, 220)]:
            with self.assertRaises(AppError):
                weather.coordinates(*pair)


class OAuthTests(unittest.TestCase):
    def test_pkce_rfc_example(self):
        self.assertEqual(
            spotify.code_challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"),
            "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
        )

    def test_callback_binds_path_host_and_one_matching_state(self):
        host = "127.0.0.1:8888"
        expected = spotify.redirect_uri(8888)
        self.assertEqual(expected, f"http://{host}/callback")
        self.assertEqual(spotify.callback_result("/callback?state=a&code=b", host, host, "a"), (200, "b", True))
        self.assertEqual(spotify.callback_result("/callback?state=x&code=b", host, host, "a"), (400, None, False))
        self.assertEqual(spotify.callback_result("/callback?state=a&state=a&code=b", host, host, "a"), (400, None, False))
        self.assertEqual(spotify.callback_result("/callback?state=%C3%A9&code=b", host, host, "a"), (400, None, False))
        self.assertEqual(spotify.callback_result("/callback?state=a&code=b", "localhost:8888", host, "a"), (404, None, False))
        self.assertEqual(spotify.callback_result("/callback?state=a&error=access_denied", host, host, "a"), (200, None, True))


class SpotifyTests(unittest.TestCase):
    @patch("weather_cli.spotify.request_json")
    def test_search_uses_new_limits_skips_invalid_items_and_dedupes(self, http):
        http.return_value = {"tracks": {"items": [None, PAYLOAD | {"is_playable": False}, PAYLOAD, PAYLOAD]}}
        self.assertEqual(spotify.find_tracks("fake-token", "romantic", 12, "IN"), [A_TRACK])
        self.assertGreater(http.call_count, 1)
        for call in http.call_args_list:
            url = urlsplit(call.args[0])
            query = parse_qs(url.query)
            self.assertEqual(url.path, "/v1/search")
            self.assertEqual(query["type"], ["track"])
            self.assertLessEqual(int(query["limit"][0]), 10)
            self.assertNotIn("body", call.kwargs)

    @patch("weather_cli.spotify.request_json")
    def test_creation_private_current_endpoints_one_add(self, http):
        http.side_effect = [{"id": PLAYLIST_ID}, {"snapshot_id": "test"}]
        result = spotify.create_private("fake-token", "romantic", [A_TRACK, A_TRACK])
        self.assertEqual(result.url, f"https://open.spotify.com/playlist/{PLAYLIST_ID}")
        self.assertEqual(http.call_count, 2)
        create, add = http.call_args_list
        self.assertTrue(create.args[0].endswith("/v1/me/playlists"))
        payload = json.loads(create.kwargs["body"])
        self.assertIs(payload["public"], False)
        self.assertIs(payload["collaborative"], False)
        self.assertTrue(add.args[0].endswith(f"/v1/playlists/{PLAYLIST_ID}/items"))
        self.assertEqual(json.loads(add.kwargs["body"]), {"uris": [A_TRACK.uri]})

    @patch("weather_cli.spotify.request_json")
    def test_partial_failure_preserves_link_no_retry(self, http):
        http.side_effect = [{"id": PLAYLIST_ID}, ProviderError("Spotify", 429, "60")]
        with self.assertRaises(spotify.PartialPlaylist) as info:
            spotify.create_private("fake-token", "romantic", [A_TRACK])
        self.assertIn(f"https://open.spotify.com/playlist/{PLAYLIST_ID}", str(info.exception))
        self.assertIn("60 seconds", str(info.exception))
        self.assertEqual(http.call_count, 2)

    @patch("weather_cli.spotify.request_json")
    def test_no_tracks_never_writes(self, http):
        with self.assertRaises(AppError):
            spotify.create_private("fake-token", "romantic", [])
        http.assert_not_called()


class EntryPointTests(unittest.TestCase):
    defaults = ["--lat", "1", "--lon", "2", "--client-id", CLIENT_ID]

    def invoke(self, *, extra=None, terminal=True, answer="", tracks=None, broken=False):
        output, errors = StringIO(), StringIO()
        track_list = [A_TRACK] if tracks is None else tracks
        stdin = Mock(isatty=lambda: terminal)
        rain = weather.Weather("Light rain", 23, "2026-11-30T09:00", "romantic")
        result = spotify.Playlist(PLAYLIST_ID, f"https://open.spotify.com/playlist/{PLAYLIST_ID}")
        with (patch("weather_cli.__main__.current_weather", return_value=rain),
              patch("weather_cli.__main__.authorize", return_value="fake-token") as auth,
              patch("weather_cli.__main__.find_tracks", return_value=track_list),
              patch("weather_cli.__main__.sys.stdin", stdin),
              patch("builtins.input", return_value=answer) as prompt,
              patch("weather_cli.__main__.create_private", return_value=result,
                    side_effect=spotify.PartialPlaylist(result, "test") if broken else None) as write,
              redirect_stdout(output), redirect_stderr(errors)):
            status = cli.main(self.defaults + (extra or []))
        return status, output.getvalue(), errors.getvalue(), auth, prompt, write

    def test_weather_only_does_not_authenticate(self):
        status, output, _, auth, prompt, write = self.invoke(extra=["--weather-only"])
        self.assertEqual(status, 0)
        self.assertIn("Mood: romantic", output)
        auth.assert_not_called()
        prompt.assert_not_called()
        write.assert_not_called()

    def test_preview_cancellation_and_noninteractive_input_do_not_write(self):
        for params in [{"answer": "yes"}, {"terminal": False, "answer": "CREATE"}, {"extra": ["--preview-only"], "answer": "CREATE"}, {"tracks": []}]:
            status, _, _, auth, _, write = self.invoke(**params)
            self.assertEqual(status, 0)
            if params.get("terminal") is False or params.get("extra"):
                auth.assert_called_once_with(CLIENT_ID, 8888, allow_write=False)
            write.assert_not_called()

    def test_explicit_confirmation_uses_the_displayed_track(self):
        status, output, _, _, prompt, write = self.invoke(answer="CREATE")
        self.assertEqual(status, 0)
        self.assertIn("Tum Se Hi", output)
        self.assertIn("Created your private playlist", output)
        prompt.assert_called_once()
        write.assert_called_once_with("fake-token", "romantic", [A_TRACK])

    def test_partial_result_exit_code_and_link(self):
        status, _, errors, _, _, _ = self.invoke(answer="CREATE", broken=True)
        self.assertEqual(status, 2)
        self.assertIn(PLAYLIST_ID, errors)


if __name__ == "__main__":
    unittest.main()
