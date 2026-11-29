# Weather Mix for Flask

## Windows quick start

Install Python 3.10 or newer with the Windows Python launcher. Download weather-mix-windows.zip to Downloads. In PowerShell run:

```powershell
$project = Join-Path $HOME "weather-mix-local"
Expand-Archive "$HOME/Downloads/weather-mix-windows.zip" -DestinationPath $project
Set-Location $project
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r flask_site/requirements.txt
$env:SPOTIFY_CLIENT_ID = Read-Host "Public Spotify client ID"
.\.venv\Scripts\python.exe -m flask_site
```

Open http://127.0.0.1:5000/ in your browser. Press Ctrl+C in PowerShell to stop. For later runs, use the existing folder and repeat the last two commands. For weather only, press Enter at the client ID prompt.

Choose **Match the weather** (default) or select a mood and click **Apply mood**. The active playlist mood stays visible through Spotify login. Changing it clears the previous track preview.

## macOS and Linux

From the repository root, using Python 3.10 or newer on macOS or Linux:

```sh
python3 -m venv ~/.weather-mix-venv
. ~/.weather-mix-venv/bin/activate
python -m pip install -r flask_site/requirements.txt
export SPOTIFY_CLIENT_ID='your public Spotify app client ID'
python -m flask_site
```

Open http://127.0.0.1:5000/ on the same computer. On Windows activate the environment with Scripts/Activate.ps1 and set the public ID with PowerShell’s $env:SPOTIFY_CLIENT_ID. Weather works without Spotify configuration. The registered Spotify redirect must match http://127.0.0.1:5000/callback exactly. Use an account authorized for the Development Mode app.

Search for a city and choose a match, or click **Use my current location** and approve the browser prompt. Open-Meteo supplies local conditions. Connect Spotify and select **Preview tracks** for up to eight Hindi/Bollywood tracks (market IN). Click a track to listen on Spotify. **Create new private playlist** saves the displayed selection once. If confirmation fails, check your Spotify library before making another preview.

Run the local single-process entry point above. It keeps location, OAuth credentials and previews in memory, expires idle sessions after one hour, and forgets sessions on restart. Reconnect if Spotify reports an expired token. No client secret or dotenv file is needed.

Offline checks from the repository root:

```sh
python -m unittest weather_cli.test_cli flask_site.test_site
```

Based on [koustav24’s Weather-Based Music Playlist Generator](https://github.com/koustav24/Weather-Based-Music-Playlist-Generator). See the root LICENSE.
