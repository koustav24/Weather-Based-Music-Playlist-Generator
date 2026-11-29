const MOODS = {
  "clear sky": {
    "mood": "cheerful",
    "keywords": [
      "hindi happy songs",
      "bollywood upbeat",
      "hindi party songs",
      "desi beats"
    ]
  },
  "few clouds": {
    "mood": "pleasant",
    "keywords": [
      "hindi melodious songs",
      "bollywood romantic",
      "hindi chill music",
      "bollywood feel good"
    ]
  },
  "scattered clouds": {
    "mood": "thoughtful",
    "keywords": [
      "hindi soft songs",
      "bollywood soothing",
      "indian acoustic",
      "hindi melodious"
    ]
  },
  "broken clouds": {
    "mood": "nostalgic",
    "keywords": [
      "hindi nostalgia",
      "bollywood classics",
      "old hindi songs",
      "retro bollywood"
    ]
  },
  "overcast clouds": {
    "mood": "melancholic",
    "keywords": [
      "hindi sad songs",
      "bollywood emotional",
      "indian melancholy",
      "hindi introspective"
    ]
  },
  "light rain": {
    "mood": "romantic",
    "keywords": [
      "hindi rain songs",
      "bollywood romantic",
      "indian monsoon music",
      "baarish songs"
    ]
  },
  "moderate rain": {
    "mood": "emotional",
    "keywords": [
      "hindi emotional songs",
      "bollywood sad",
      "hindi soulful",
      "hindi rain ballads"
    ]
  },
  "heavy rain": {
    "mood": "dramatic",
    "keywords": [
      "hindi dramatic songs",
      "bollywood intense",
      "indian classical fusion",
      "hindi powerful ballads"
    ]
  },
  "thunderstorm": {
    "mood": "intense",
    "keywords": [
      "hindi rock",
      "bollywood intense",
      "indian fusion",
      "hindi powerful songs"
    ]
  },
  "light snow": {
    "mood": "serene",
    "keywords": [
      "hindi peaceful songs",
      "bollywood ambient",
      "indian instrumental",
      "hindi calming music"
    ]
  },
  "snow": {
    "mood": "peaceful",
    "keywords": [
      "hindi devotional",
      "indian classical",
      "bollywood soothing",
      "hindi winter songs"
    ]
  },
  "mist": {
    "mood": "mysterious",
    "keywords": [
      "hindi atmospheric",
      "bollywood mysterious",
      "indian fusion ambient",
      "hindi mellow"
    ]
  },
  "fog": {
    "mood": "mysterious",
    "keywords": [
      "hindi atmospheric",
      "bollywood mysterious",
      "indian fusion ambient",
      "hindi mellow"
    ]
  },
  "hot": {
    "mood": "summer",
    "keywords": [
      "hindi summer songs",
      "bollywood dance",
      "indian hot weather songs",
      "desi party"
    ]
  },
  "cold": {
    "mood": "cozy",
    "keywords": [
      "hindi winter songs",
      "bollywood soothing",
      "indian slow music",
      "hindi cozy songs"
    ]
  },
  "default": {
    "mood": "general",
    "keywords": [
      "popular hindi songs",
      "bollywood hits",
      "hindi top songs",
      "trending bollywood"
    ]
  }
};
const ARTISTS = ["arijit singh","shreya ghoshal","sonu nigam","neha kakkar","badshah","atif aslam","a.r. rahman","lata mangeshkar","kishore kumar","mohammed rafi","kumar sanu","alka yagnik","udit narayan","jubin nautiyal","honey singh","vishal dadlani","shaan","kk","shankar mahadevan","pritam","amit trivedi","diljit dosanjh","sunidhi chauhan","monali thakur","armaan malik","darshan raval","shilpa rao","vishal mishra","tulsi kumar","dhvani bhanushali"];
const TITLE_HINTS = ["bollywood","hindi","desi","bhangra","punjabi","indian","dil","pyaar","ishq","sanam","tum","tera","mera","tu ","main","jaan","kyun","hai"];
const SCOPE = "playlist-modify-private";
export const REDIRECT = "https://koustav24.github.io/Weather-Based-Music-Playlist-Generator/live/";
const KEY = "monsoon-live.pkce.v1";
const BASE = "https://api.spotify.com/v1/";
const BASE64 = (bytes) => btoa(String.fromCharCode(...bytes)).replaceAll("+","-").replaceAll("/","_").replace(/=+$/,"");
export const isClientId = (id) => /^[A-Za-z0-9]{32}$/.test(id);
export const roundCoord = (value) => Math.round(value * 10) / 10;

function url(base, params) {
  const address = new URL(base);
  address.search = new URLSearchParams(params);
  return address;
}

export async function beginSpotify({clientId, storage, crypto}) {
  if (!isClientId(clientId)) throw Error("Spotify setup is not configured yet.");
  const verifier = BASE64(crypto.getRandomValues(new Uint8Array(48)));
  const state = BASE64(crypto.getRandomValues(new Uint8Array(32)));
  const challenge = BASE64(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  storage.setItem(KEY, JSON.stringify({verifier, state, issued: Date.now()}));
  return url("https://accounts.spotify.com/authorize", {
    client_id: clientId, redirect_uri: REDIRECT, response_type:"code",
    code_challenge_method:"S256", code_challenge: challenge, scope:SCOPE, state
  });
}

export async function finishSpotify({clientId, callback, storage, fetcher=fetch}) {
  const pending = storage.getItem(KEY);
  storage.removeItem(KEY);
  if (!isClientId(clientId)) throw Error("Spotify setup is not configured yet.");
  let saved;
  try { saved = JSON.parse(pending); } catch { throw Error("Invalid sign-in attempt. Please connect again."); }
  const age = Date.now() - Number(saved?.issued);
  if (!saved || !Number.isFinite(age) || age < 0 || age > 15 * 60 * 1000 ||
      !/^[A-Za-z0-9_-]{43}$/.test(saved.state) || !/^[A-Za-z0-9_-]{64}$/.test(saved.verifier) ||
      callback.get("state") !== saved.state) {
    throw Error("Spotify sign-in expired or didn't match. Please connect again.");
  }
  if (callback.has("error")) throw Error("Spotify sign-in was not approved.");
  if (!callback.get("code")) throw Error("Spotify didn't return a sign-in code.");
  const result = await fetcher("https://accounts.spotify.com/api/token", {
    method: "POST", redirect:"error", signal:AbortSignal.timeout(15000), headers: {"Content-Type":"application/x-www-form-urlencoded"},
    body: new URLSearchParams({ client_id:clientId, grant_type:"authorization_code",
      code:callback.get("code"), redirect_uri:REDIRECT, code_verifier:saved.verifier })
  });
  if (!result.ok) throw Error("Spotify could not complete sign-in. Check app access and try again.");
  const payload = await result.json();
  if (!payload.access_token || !Number.isFinite(Number(payload.expires_in)) ||
      !String(payload.scope || "").split(" ").includes(SCOPE)) {
    throw Error("Spotify did not grant private-playlist access.");
  }
  return {token: payload.access_token, expiresAt: Date.now() + Number(payload.expires_in) * 1000};
}

export async function findCity(name, fetcher=fetch) {
  const response = await fetcher(url("https://geocoding-api.open-meteo.com/v1/search",
    { name, count: "5", language: "en", format: "json" }));
  if (!response.ok) throw Error("City search is temporarily unavailable.");
  const {results} = await response.json();
  return (results || []).filter(x=>Number.isFinite(x.latitude)&&Number.isFinite(x.longitude)).map(x=>({
    latitude:x.latitude, longitude:x.longitude,
    label:[x.name,x.admin1,x.country].filter(Boolean).filter((s,i,a)=>a.indexOf(s)===i).join(", ")
  }));
}

function weatherKey(code, temperature) {
  if ([95,96,99].includes(code)) return "thunderstorm";
  if ([45,48].includes(code)) return "fog";
  if ([73,75,77,86].includes(code)) return "snow";
  if ([71,85].includes(code)) return "light snow";
  if ([65,67,82].includes(code)) return "heavy rain";
  if ([63,66,81].includes(code)) return "moderate rain";
  if ([51,53,55,56,57,61,80].includes(code)) return "light rain";
  if (code === 3) return "overcast clouds";
  if (code === 2) return "scattered clouds";
  if (temperature > 30) return "hot";
  if (temperature < 10) return "cold";
  if (code === 0) return "clear sky";
  if (code === 1) return "few clouds";
  return "default";
}

export async function getWeather({latitude,longitude,label}, fetcher=fetch) {
  if (![latitude,longitude].every(Number.isFinite)||Math.abs(latitude)>90||Math.abs(longitude)>180)
    throw Error("Invalid location.");
  const response = await fetcher(url("https://api.open-meteo.com/v1/forecast",
    {latitude:String(roundCoord(latitude)),longitude:String(roundCoord(longitude)),
    current:"temperature_2m,weather_code,cloud_cover,precipitation",timezone:"auto"}));
  if (!response.ok) throw Error("Current weather is temporarily unavailable.");
  const {current,timezone_abbreviation} = await response.json();
  if (!current || !Number.isFinite(current.weather_code) || !Number.isFinite(current.temperature_2m))
    throw Error("Open-Meteo did not return current weather for that location.");
  const key = weatherKey(current.weather_code,current.temperature_2m);
  // Keep display data only, not coordinates. Device-location labels never contain a city or coordinates.
  return {label,key,temperature:current.temperature_2m,clouds:current.cloud_cover,
    rain:current.precipitation,time:current.time,timezone:timezone_abbreviation,...MOODS[key]};
}

const validUri = (uri) => typeof uri === "string" && /^spotify:track:[A-Za-z0-9]{22}$/.test(uri);
const normalize = (s) => String(s || "").toLowerCase().trim();
function hindiHints(song) {
  return song.artists.some(artist=>ARTISTS.some(name=>normalize(artist).includes(name))) ||
    TITLE_HINTS.some(hint=>normalize(song.name).includes(hint)) ||
    ["bollywood","hindi","desi","indian"].some(hint=>normalize(song.album).includes(hint));
}

export function rankTracks(items, max=25) {
  const ids = new Set(), names = new Set(), valid = [];
  for (const x of items) {
    const song = { name:x?.name, uri:x?.uri, artists:(x?.artists||[]).map(a=>a?.name).filter(Boolean),
      album:x?.album?.name };
    const title = normalize(song.name);
    if (!validUri(song.uri)||!title||ids.has(song.uri)||names.has(title)||!hindiHints(song)) continue;
    ids.add(song.uri);names.add(title);
    // Development mode can omit popularity. Default to the original script's neutral 50/100.
    const popularity = Number.isFinite(x.popularity) ? Math.max(0,Math.min(100,x.popularity)) : 50;
    const oddDuration = Number.isFinite(x.duration_ms) && (x.duration_ms < 60000 || x.duration_ms > 480000);
    valid.push({...song,score:popularity * (oddDuration ? .9 : 1)});
  }
  return valid.sort((a,b)=>b.score - a.score).slice(0,max);
}

async function spotify(path, token, fetcher, options) {
  const response = await fetcher(new URL(path,BASE), {
    ...options, redirect:"error", signal:AbortSignal.timeout(15000), headers: {Authorization:"Bearer "+token,...options?.headers}
  });
  if (!response.ok) {
    const err = Error(response.status===401?"Spotify session expired. Reconnect before continuing.":
      response.status===403?"Spotify did not allow this account or action. Check your developer app's permitted users and Premium eligibility.":
      response.status===429?"Spotify rate limited this request. Wait and try again manually.":
      "Spotify returned HTTP "+response.status+".");
    err.status=response.status;
    throw err;
  }
  return response.status===204 ? {} : response.json();
}

export async function previewTracks(weather, token, fetcher=fetch) {
  const all = [];
  for (const q of weather.keywords) {
    const query = new URLSearchParams({q,type:"track",limit:"10",market:"IN"});
    const data = await spotify("search?"+query,token,fetcher);
    all.push(...(data.tracks?.items||[]));
  }
  return rankTracks(all);
}

export async function createPlaylist({weather, tracks, token, fetcher=fetch}) {
  const uris = [...new Set(tracks.map(t=>t.uri).filter(validUri))].slice(0,25);
  if (!uris.length) throw Error("Preview at least one song first.");
  const name = ("Monsoon Mix · "+weather.mood).slice(0,90);
  const body = JSON.stringify({name,public:false,description:("Weather-inspired Hindi selections for "+weather.mood+".").slice(0,180)});
  const headers = {"Content-Type":"application/json"};
  let playlist;
  try { playlist = await spotify("me/playlists",token,fetcher,{method:"POST",headers,body}); }
  catch(error) { error.playlistName = name; throw error; }
  if (!/^[A-Za-z0-9]{22}$/.test(playlist?.id || "")) {
    const err = Error("Spotify returned no usable playlist ID. Check your library before creating another playlist.");
    err.playlistName=name; throw err;
  }
  const link = "https://open.spotify.com/playlist/"+playlist.id;
  try {
    await spotify("playlists/"+playlist.id+"/items",token,fetcher,
      {method:"POST",headers,body:JSON.stringify({uris})});
    return {link,name,count:uris.length};
  } catch(error) {
    return {link,name,count:0,partial:true,error:error.message};
  }
}
