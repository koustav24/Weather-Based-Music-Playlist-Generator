import logging
from . import create_app

if __name__ == "__main__":
    # OAuth callback query parameters must stay out of access logs.
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    create_app().run(host="127.0.0.1", port=5000, threaded=False, load_dotenv=False)
