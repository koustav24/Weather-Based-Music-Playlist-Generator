"""Command-line entry point. Explicit confirmation is required for Spotify writes."""
import argparse
import os
import re
import sys

from .spotify import authorize, create_private, find_tracks, PartialPlaylist, redirect_uri
from .transport import AppError
from .weather import city_options, coordinates, current_weather


def terminal_text(value: str) -> str:
    """Suppress control characters and terminal escape sequences in API results."""
    return "".join(c if c.isprintable() else " " for c in value)


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="Preview and optionally save a private, weather-based Hindi/Bollywood Spotify mix.")
    location = cli.add_mutually_exclusive_group(required=True)
    location.add_argument("--city", help="City name, looked up in Open-Meteo")
    location.add_argument("--lat", type=float, help="Explicit latitude; requires --lon")
    cli.add_argument("--lon", type=float, help="Explicit longitude; use with --lat")
    cli.add_argument("--country", help="ISO 3166-1 alpha-2 country filter for city search, e.g. IN")
    cli.add_argument("--choice", type=int, choices=range(1, 6), help="Use this numbered city result")
    cli.add_argument("--weather-only", action="store_true", help="Show weather and mood without contacting Spotify")
    cli.add_argument("--preview-only", action="store_true", help="Show tracks without offering to write a playlist")
    cli.add_argument("--client-id", help="Spotify public client ID; defaults to SPOTIFY_CLIENT_ID in the process environment")
    cli.add_argument("--port", type=int, default=8888, help="Registered OAuth callback port (default 8888)")
    cli.add_argument("--market", default="IN", help="Spotify market hint; the Spotify account market may take precedence")
    cli.add_argument("--count", type=int, default=12, choices=range(1, 21), metavar="1–20", help="Maximum tracks to preview (default 12)")
    return cli


def country_code(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    if not re.fullmatch(r"[a-zA-Z]{2}", value):
        raise AppError(f"{field} must be a two-letter country code.")
    return value.upper()


def select_city(city: str, country: str | None, choice: int | None):
    city = city.strip()
    if not 2 <= len(city) <= 100:
        raise AppError("Enter a city name of 2–100 characters.")
    options = city_options(city, country)
    if choice is None and len(options) == 1:
        return options[0]
    if choice is None:
        print("Choose a location:")
        for index, option in enumerate(options, 1):
            print(f"  {index}. {terminal_text(option.label)} ({option.latitude:.3f}, {option.longitude:.3f})")
        if not sys.stdin.isatty():
            raise AppError("Several places matched. Rerun with --choice N or use coordinates.")
        try:
            selection = input("Location number (Enter to cancel): ").strip()
        except EOFError:
            selection = ""
        if not selection:
            raise AppError("No location selected.")
        if not selection.isascii() or not selection.isdigit() or len(selection) != 1:
            raise AppError("Select a listed location number.")
        choice = int(selection)
    if not 1 <= choice <= len(options):
        raise AppError("Select a listed location number.")
    return options[choice - 1]


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    args = cli.parse_args(argv)
    try:
        country = country_code(args.country, "Country")
        market = country_code(args.market, "Market")
        if args.city is not None:
            if args.lon is not None:
                raise AppError("Use either --city or --lat and --lon.")
            place = select_city(args.city, country, args.choice)
        else:
            if args.lon is None or country or args.choice is not None:
                raise AppError("Use --lat and --lon together; --country and --choice are for city lookup only.")
            place = coordinates(args.lat, args.lon)
        weather = current_weather(place)
        print(f"{terminal_text(place.label)}: {weather.description}, {weather.temperature:.1f} °C")
        print(f"Local weather time: {terminal_text(weather.local_time)} | Mood: {weather.mood}")
        if args.weather_only:
            return 0

        if not 1024 <= args.port <= 65535:
            raise AppError("The OAuth port must be from 1024 to 65535.")
        client_id = (args.client_id or os.environ.get("SPOTIFY_CLIENT_ID", "")).strip()
        if not client_id:
            raise AppError(f"Supply your public Spotify client ID with --client-id or SPOTIFY_CLIENT_ID. Register {redirect_uri(args.port)} in the Spotify Dashboard.")
        can_create = not args.preview_only and sys.stdin.isatty()
        token = authorize(client_id, args.port, allow_write=can_create)
        tracks = find_tracks(token, weather.mood, args.count, market)
        if not tracks:
            print("No eligible Spotify tracks matched. Nothing was created.")
            return 0
        print(f"\nWeather Mix: {weather.mood.title()} | {len(tracks)} selected track(s)")
        for index, track in enumerate(tracks, 1):
            print(f"  {index:>2}. {terminal_text(track.name)} | {terminal_text(', '.join(track.artists))}")
        if not can_create:
            print("Preview only. Nothing was created.")
            return 0
        try:
            confirmation = input("\nType CREATE to save these tracks in a new private Spotify playlist: ").strip()
        except EOFError:
            confirmation = ""
        if confirmation != "CREATE":
            print("Canceled. Nothing was created.")
            return 0
        playlist = create_private(token, weather.mood, tracks)
        print(f"Created your private playlist with {len(tracks)} tracks: {playlist.url}")
        return 0
    except KeyboardInterrupt:
        print("\nStopped. If Spotify was already saving, check Your Library before retrying.", file=sys.stderr)
        return 130
    except PartialPlaylist as exc:
        print(exc, file=sys.stderr)
        return 2
    except AppError as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
