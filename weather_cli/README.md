# Local Python weather-to-Spotify playlist

Run these commands from the repository root. Python 3.10+ is required; there are no extra Python packages to install.

```sh
python -m weather_cli --city "New Delhi" --country IN --weather-only
python -m weather_cli --lat 28.61 --lon 77.21 --weather-only
```

On Windows, `py -3 -m weather_cli` also works. If a city has multiple matches, choose the numbered result; with redirected input, use `--choice N` or coordinates instead. Only the city name and/or chosen coordinates are sent to Open-Meteo. No IP geolocation or location polling is used.

## Spotify setup

1. Open the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard), select your Web API app, and register **`http://127.0.0.1:8888/callback`** exactly in its redirect URIs. If you use another port, register the corresponding URI and pass `--port`.
2. Use the app's **public client ID**, never its client secret. The Spotify development-mode app owner needs Premium; the authorizing account must have access to the app. See the [February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide).
3. Preview tracks without creating a playlist:

   ```sh
   python -m weather_cli --city "New Delhi" --country IN --client-id YOUR_PUBLIC_CLIENT_ID --preview-only
   ```

   The browser handles Spotify sign-in and consent. This CLI does not prompt for passwords or OTPs. The one-time callback listens only on `127.0.0.1` for up to three minutes. It uses OAuth PKCE and a state check; tokens stay in memory. The CLI never reads a dotenv file. You can also set `SPOTIFY_CLIENT_ID` directly in your shell.

4. Remove `--preview-only` to see the same kind of preview and get a save prompt. Enter **CREATE** only if you want the displayed tracks in a **new private** playlist. Redirected/piped input is always preview-only. Preview-only runs do not request Spotify’s private playlist write permission. The playlist name does not include your location. Nothing is scheduled; no existing playlist is modified. If adding tracks fails after creation, the CLI shows the new playlist link and will not retry the write automatically.

Weather conditions select a mood; known Hindi/Bollywood songs are seeded by exact track and artist, with limited artist/keyword fallbacks. This is a rule-based heuristic, not language identification or an audio analysis result. Fallback tracks can be looser mood matches. Spotify controls market availability and may return fewer tracks than requested. The CLI uses search limits of ten or less, `POST /me/playlists` and `POST /playlists/{id}/items`, without deprecated audio features, recommendations, or track-edit endpoints.

Sources: [Open-Meteo API](https://open-meteo.com/en/docs) and [geocoding](https://open-meteo.com/en/docs/geocoding-api); [Spotify OAuth PKCE](https://developer.spotify.com/documentation/web-api/tutorials/code-pkce-flow) and [loopback redirect requirements](https://developer.spotify.com/documentation/web-api/concepts/redirect_uri).

## Tests

```sh
python -m unittest discover -s weather_cli -p "test_*.py" -v
```

The tests mock Spotify transport and don't create real playlists.
