# Weather Mix v2 · Weather-Based Music Playlist Generator

Run the Flask website locally to match Hindi and Bollywood tracks to current weather or your own mood. Search for a city or grant location access, preview the picks, then choose whether to create a new private Spotify playlist.

## Run Flask locally

From the repository root with Python 3.10 or newer, use PowerShell on Windows:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r flask_site/requirements.txt
$env:SPOTIFY_CLIENT_ID = Read-Host "Public Spotify client ID"
.\.venv\Scripts\python.exe -m flask_site
```

On macOS or Linux:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r flask_site/requirements.txt
export SPOTIFY_CLIENT_ID='your public client ID'
python -m flask_site
```

Open **http://127.0.0.1:5000/**. Register **http://127.0.0.1:5000/callback** in your Spotify app. For weather only, omit the client ID step. Flask uses Open-Meteo and Spotify PKCE, with credentials and previews held in memory. [Flask guide](flask_site/README.md)

## Browser demos and terminal options

- GitHub Pages serves the [offline sample](https://koustav24.github.io/Weather-Based-Music-Playlist-Generator/) and the [browser-only live demo](https://koustav24.github.io/Weather-Based-Music-Playlist-Generator/live/). The Flask server runs separately.
- The shared Python CLI supports a weather-only lookup with `python -m weather_cli --city "New Delhi" --country IN --weather-only`. [CLI usage and Spotify setup](weather_cli/README.md)
- The original scheduled updater still starts with `python app.py`. In a Python 3.11 environment install `python -m pip install -r requirements.txt` and set WEATHER_API_KEY, SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI and PLAYLIST_ID privately in your environment. CITY and UPDATE_INTERVAL are optional. This legacy workflow uses OpenWeatherMap and **replaces tracks in the configured playlist**. The default update interval is one hour. Stop it with Ctrl+C.

## Offline verification

```sh
python -m pip install -r requirements.txt -r flask_site/host-requirements.txt
python -m unittest discover -s tests -v
python -m unittest weather_cli.test_cli flask_site.test_site flask_site.test_host -v
```

[CI](https://github.com/koustav24/Weather-Based-Music-Playlist-Generator/actions/workflows/ci.yml) runs on Python 3.11 with mocked weather and Spotify calls. See the [hosted Flask settings](flask_site/HOSTING.md) for single-process HTTPS deployment.

Original project by [koustav24](https://github.com/koustav24/Weather-Based-Music-Playlist-Generator). [MIT License](LICENSE)
