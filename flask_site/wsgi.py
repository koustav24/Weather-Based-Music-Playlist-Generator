"""Render terminates TLS and supplies the service's canonical hostname."""
import os

from . import create_app

app = create_app(hosted_domain=os.environ["RENDER_EXTERNAL_HOSTNAME"])
