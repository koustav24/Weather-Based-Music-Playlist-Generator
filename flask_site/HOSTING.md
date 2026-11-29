# Flask v2 on Render Free

Use one free web service, one instance, one synchronous Gunicorn worker and one thread. Use a clean deployment source containing only flask_site/, weather_cli/ and LICENSE. The source-only branch can be generated from the release with git archive restricted to these paths. Keep the existing static demos available while checking the new service.

| Setting | Value |
| --- | --- |
| Runtime | Python 3 |
| Build | pip install -r flask_site/host-requirements.txt |
| Start | gunicorn --workers 1 --worker-class sync --threads 1 --timeout 180 --bind 0.0.0.0:$PORT flask_site.wsgi:app |
| Health check | /healthz |
| Spotify environment | SPOTIFY_CLIENT_ID (public app ID) |
| Callback | https://YOUR-ASSIGNED-HOST.onrender.com/callback |

Render supplies RENDER_EXTERNAL_HOSTNAME. Register the exact assigned URL plus /callback in Spotify and retain existing redirects. Use HTTPS, leave Gunicorn access logging disabled, and avoid recording callback query strings at the proxy. Use a free workspace with no payment method or billable overages.

The app caps visitor records at 128 and expires hosted sessions after 20 idle minutes. Health checks allocate no session. Each visitor gets an opaque signed session cookie. Tokens, PKCE verifier, preview and single-use form values live in worker memory. A restart, idle spin-down, worker timeout or redeploy clears them. Reconnect and rebuild the preview. If interrupted during a save, check Your Library before trying again. Multiple workers, threads, instances and stateless/serverless deployments are unsupported by this configuration.

Check the assigned HTTPS home page, consent/location fallback, live weather and the authorization redirect before announcing a public URL. Spotify Development Mode access is limited to authorized accounts.

[Render Flask guide](https://render.com/docs/deploy-flask) · [Free plan limits](https://render.com/docs/free)
