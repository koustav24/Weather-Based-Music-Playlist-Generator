# 🎶 Weather-Based Music Playlist Generator ( Hindi )

> **Automatically curate your Spotify playlist with Hindi songs that match your city’s weather!**

---


This project updates your Spotify playlist with Bollywood/Hindi songs that fit the current weather in your city. The updater repeats while the Python process is running. The default interval is one hour.

---

## ✨ Features

- 🌤️ **Real-time weather detection** for your city
- 🎵 **Smart Hindi/Bollywood song selection** based on weather mood
- 🎧 **Automatic Spotify playlist updates**
- ⏱️ **Runs on a schedule** (customizable interval)
- 📝 **Playlist name & description** reflect current weather

---

## 📋 Requirements

- Python 3.11 (the version tested by CI)
- Spotify account
- Spotify Developer application credentials
- OpenWeatherMap API key

---

## 🚀 Quick Start

### 1️⃣ Clone the Repository

```bash
git clone https://github.com/koustav24/Weather-Based-Music-Playlist-Generator.git
cd Weather-Based-Music-Playlist-Generator
```

### 2️⃣ Create a Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

### 4️⃣ Set Up Environment Variables

Create a `.env` file in the root directory and configure it as shown in the template below.

---

## 📄 `.env` File Template

```plaintext
# Spotify API Credentials
SPOTIFY_CLIENT_ID=your_spotify_client_id
SPOTIFY_CLIENT_SECRET=your_spotify_client_secret

# OpenWeatherMap API Key
WEATHER_API_KEY=your_openweather_api_key

# App Configuration
SPOTIFY_REDIRECT_URI=your_registered_callback_url
PLAYLIST_ID=your_spotify_playlist_id
CITY=Rohtak
UPDATE_INTERVAL=3600
```

> ⚠️ **Important**: Never share your `.env` file or API credentials publicly.

---

## 🏃‍♂️ Running the App

1. **Start the Application**:
    ```bash
    python app.py
    ```

2. Spotify OAuth may open a browser the first time. Weather and update logs appear in the terminal; the project does not have a web interface.
3. Use a playlist you own and are comfortable overwriting: the updater replaces its tracks and changes its name and description. Keep the terminal open for recurring updates; press Ctrl+C to stop.

---

## Continuous integration

[GitHub Actions](https://github.com/koustav24/Weather-Based-Music-Playlist-Generator/actions/workflows/ci.yml) checks pushes and pull requests on Python 3.11. It installs the project dependencies, checks dependency compatibility, compiles the Python files, and runs offline unit and smoke tests. Tests mock Spotify and weather responses; they need no credentials and make no playlist changes. The workflow does not deploy or start a hosted updater.

Run the same offline tests locally after installing the dependencies:

```bash
python -m unittest discover -s tests -v
```

---

## 🤝 Contributing

Contributions are welcome! Feel free to fork the repository and submit a pull request.

---

## 📜 License

This project is licensed under the [MIT License](LICENSE).

---

Happy playlist generating! 🎵
