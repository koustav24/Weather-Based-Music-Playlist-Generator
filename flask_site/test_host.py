import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from flask_site import create_app


class HostedAppTest(unittest.TestCase):
    def test_hosted_pkce_uses_canonical_https_origin(self):
        domain = "weather-mix-test.onrender.com"
        base = "https://" + domain
        app = create_app(hosted_domain=domain)
        app.config["CLIENT_ID"] = "a" * 32
        client = app.test_client()
        page = client.get("/", base_url=base)
        self.assertIn("Secure", page.headers["Set-Cookie"])
        token = page.text.split('name="form" value="')[1].split('"')[0]
        response = client.post("/connect", data={"form": token}, base_url=base)
        params = parse_qs(urlsplit(response.location).query)
        self.assertEqual(params["redirect_uri"], [base + "/callback"])
        self.assertEqual(client.get("/", base_url="https://other.example").status_code, 400)
        with patch("weather_cli.spotify.exchange_code", return_value="offline") as exchange:
            result = client.get("/callback", query_string={"code": "fixture", "state": params["state"][0]}, base_url=base)
            self.assertEqual(result.status_code, 303)
            self.assertEqual(exchange.call_args.args[1], base + "/callback")
        self.assertIn("Spotify connected", client.get("/", base_url=base).text)
