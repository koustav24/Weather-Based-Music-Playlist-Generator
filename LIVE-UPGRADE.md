# Live weather and Spotify upgrade

- [Hosted weather and Spotify app](https://koustav24.github.io/Weather-Based-Music-Playlist-Generator/live/) uses consent-based browser geolocation or a city search, Open-Meteo current conditions, and Spotify OAuth PKCE.
- [Standalone Python CLI](weather_cli/README.md) supports city or coordinate input, a read-only weather check, track preview, and explicit private playlist creation. The original scheduled app is unchanged.
- [Offline sample demo](https://koustav24.github.io/Weather-Based-Music-Playlist-Generator/) remains available.

Both implementations preview the tracks before creating a **new private playlist**. They never edit an existing playlist. No client secret is needed. Development Mode Spotify users must have app access, and its owner needs Premium. The live site does not persist Spotify tokens.

## Reproduce the web deployment

Use the four runtime files in `live/`; do not publish the tests or repository root as site content. The production HTML uses the developer app's public Client ID in its `spotify-client-id` meta tag. No secret belongs in this tag. Keep the exact HTTPS callback in `live/core.js` identical to the dashboard entry. This source branch intentionally ships with a blank ID in its HTML. No provider secrets are read from the repository.

## Offline verification

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s weather_cli -p 'test_*.py' -v
node --experimental-default-type=module live/core.test.mjs
node --experimental-default-type=module live/ui.test.mjs
```
