"""Offline regression and smoke tests for the playlist updater."""

import contextlib
import io
import unittest
from unittest.mock import Mock, patch

import requests

# Do not load developer credentials, even when running locally.
with patch("dotenv.load_dotenv"):
    import app


def weather_fixture(**overrides):
    weather = {
        "description": "clear sky",
        "main": "clear",
        "temperature": 23,
        "humidity": 40,
        "wind_speed": 2,
        "clouds": 0,
        "rain": 0,
        "time": 9,
    }
    return {**weather, **overrides}


def track(track_id, name, artist, popularity):
    return {
        "id": track_id,
        "name": name,
        "artists": [{"name": artist}],
        "popularity": popularity,
        "duration_ms": 180_000,
    }


class PlaylistUpdaterTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_known_weather_maps_to_configured_mood(self):
        self.assertEqual(
            app.get_enhanced_mood_from_weather(weather_fixture()),
            app.WEATHER_MOOD_MAP["clear sky"],
        )

    def test_missing_weather_uses_default(self):
        self.assertEqual(
            app.get_enhanced_mood_from_weather(None), app.WEATHER_MOOD_MAP["default"]
        )

    def test_weather_fetch_handles_connection_error(self):
        with patch.object(
            app.requests, "get", side_effect=requests.ConnectionError("offline fixture")
        ) as get:
            self.assertIsNone(app.get_current_weather("Demo City"))
            get.assert_called_once()

    def test_candidate_search_filters_sorts_and_deduplicates(self):
        client = Mock()
        client.search.return_value = {"tracks": {"items": [
            track("low", "Aaj", "Arijit Singh", 35),
            track("nonhindi", "Western Rock", "Example Artist", 99),
            track("high", "Pal", "Shreya Ghoshal", 90),
            track("duplicate", "PAL", "Shreya Ghoshal", 95),
        ]}}
        result = app.search_and_rank_hindi_tracks_alternative(
            client, {"mood": "calm", "keywords": ["demo keyword"]}, limit=2
        )
        self.assertEqual(result, ["high", "low"])
        client.search.assert_called_once_with(
            q="demo keyword", type="track", limit=20, market="IN"
        )
        client.playlist_tracks.assert_not_called()

    def test_main_runs_one_mocked_playlist_update(self):
        client = Mock()
        client.playlist.return_value = {"name": "Test playlist"}
        client.search.return_value = {"tracks": {"items": [
            track("one", "Pal", "Shreya Ghoshal", 90),
        ]}}
        client.playlist_tracks.return_value = {"items": []}
        with (
            patch.object(app, "PLAYLIST_ID", "fixture-id"),
            patch.object(app, "authenticate_spotify", return_value=client),
            patch.object(app, "get_current_weather", return_value=weather_fixture()),
            patch.object(app.time, "sleep", side_effect=KeyboardInterrupt) as sleep,
        ):
            with self.assertRaises(KeyboardInterrupt):
                app.main()
        client.playlist_change_details.assert_called_once()
        client.playlist_replace_items.assert_called_once_with("fixture-id", [])
        client.playlist_add_items.assert_called_once_with("fixture-id", ["one"])
        sleep.assert_called_once_with(app.UPDATE_INTERVAL)


if __name__ == "__main__":
    unittest.main()
