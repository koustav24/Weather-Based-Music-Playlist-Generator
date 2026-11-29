import { isClientId, REDIRECT, beginSpotify, finishSpotify, findCity, getWeather, previewTracks, createPlaylist } from "./core.js";

const el = (id) => document.getElementById(id);
const clientId = document.querySelector('meta[name="spotify-client-id"]').content.trim();
const configured = isClientId(clientId) && window.location.origin + window.location.pathname === REDIRECT;
let auth = null, weather = null, tracks = [], busy = false, newPreview = false;
function msg(text, error=false) {
  el("status").textContent=text;
  el("status").classList.toggle("error",error);
}
function line(tag, value) {
  const item=document.createElement(tag);
  item.textContent=value;
  return item;
}
function sync() {
  const connected = !!auth && auth.expiresAt>Date.now();
  el("device").disabled=busy||!navigator.geolocation;
  el("city-search").disabled=busy;
  el("connect").hidden=connected;
  el("connect").disabled=busy||!configured;
  el("disconnect").hidden=!connected;
  el("disconnect").disabled=busy;
  el("preview").disabled=busy||!connected||!weather;
  el("create").disabled=busy||!connected||!weather||!newPreview||!tracks.length;
  el("spotify-status").textContent=connected ? "Spotify connected for this page session." :
    configured ? "Connect Spotify, then find weather and preview tracks." :
      "Spotify setup pending. Live weather is available; playlist creation isn’t configured on this address.";
  for(const button of el("city-results").querySelectorAll("button"))button.disabled=busy;
}
async function perform(job) {
  if(busy)return;
  busy=true;sync();
  try {await job();}
  catch(error){
    if(error.status===401)auth=null;
    msg(error.message||"This action could not be completed.",true);
  }
  finally{busy=false;sync();}
}
function clearPreview() {
  tracks=[];newPreview=false;el("tracks").replaceChildren();el("result").replaceChildren();
}
async function chooseLocation(place) {
  clearPreview();
  weather=null;el("weather").hidden=true;
  msg("Checking current weather…");
  weather=await getWeather(place);
  const summary=el("weather");
  summary.replaceChildren(line("strong",weather.label),line("p",weather.temperature+" °C · "+weather.key),
    line("p","Matched mood: "+weather.mood),
    line("p","Conditions time: "+String(weather.time||"").replace("T"," ")+" "+(weather.timezone||"")));
  summary.hidden=false;
  msg("Weather ready. Connect Spotify or preview tracks.");
}
el("device").addEventListener("click",()=>perform(async()=>{
  msg("Waiting for your location permission…");
  const position=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,()=>reject(Error("Location unavailable. Search for a city instead.")),{enableHighAccuracy:false,timeout:10000,maximumAge:0}));
  el("city-results").replaceChildren();
  await chooseLocation({latitude:position.coords.latitude,longitude:position.coords.longitude,label:"Near your location"});
}));
el("city-form").addEventListener("submit",event=>{
  event.preventDefault();
  return perform(async()=>{
    const name=el("city").value.trim();
    if(name.length<2){msg("Enter at least two letters for city search.",true);return;}
    const results=el("city-results");results.replaceChildren();
    msg("Finding matching places…");
    const cities=await findCity(name);
    if(!cities.length){msg("No matches. Try a different city name.",true);return;}
    for(const city of cities){
      const button=line("button",city.label);button.type="button";
      button.addEventListener("click",()=>perform(()=>chooseLocation(city)));
      results.append(button);
    }
    msg("Choose the matching city and region.");
  });
});
el("connect").addEventListener("click",()=>perform(async()=>{
  if(!configured)return;
  msg("Opening Spotify for consent…");
  window.location.assign((await beginSpotify({clientId,storage:sessionStorage,crypto:window.crypto})).href);
}));
el("disconnect").addEventListener("click",()=>{
  auth=null;clearPreview();sync();msg("Disconnected from this page.");
});
el("preview").addEventListener("click",()=>perform(async()=>{
  if(!weather||!auth||auth.expiresAt<=Date.now())return;
  clearPreview();msg("Searching Spotify for Hindi tracks…");
  tracks=await previewTracks(weather,auth.token);
  if(!tracks.length){msg("No Hindi-track matches. Try another city or weather scene.",true);return;}
  const rows=tracks.map(track=>{
    const row=line("li","");const song=line("a",track.name);song.href="https://open.spotify.com/track/"+track.uri.split(":").pop();song.target="_blank";song.rel="noopener noreferrer";
    row.append(song,document.createTextNode(" · "+track.artists.join(", ")));
    return row;
  });
  el("tracks").replaceChildren(...rows);
  newPreview=true;msg(tracks.length+" suggested tracks. Review them above, then create a private playlist if you want.");
}));
el("create").addEventListener("click",()=>perform(async()=>{
  if(!weather||!auth||auth.expiresAt<=Date.now()||!tracks.length||!newPreview)return;
  newPreview=false;msg("Creating a new private playlist…");
  try{
    const result=await createPlaylist({weather,tracks,token:auth.token});
    const link=line("a",result.name);link.href=result.link;link.target="_blank";link.rel="noopener noreferrer";
    const box=el("result");box.replaceChildren(line("p",result.partial?
      "Playlist created, but track addition could not be confirmed. Open the playlist to check before attempting again.":
      "Private playlist created with "+result.count+" tracks."),link);
    msg(result.partial?result.error:"Your playlist is ready.",!!result.partial);
  }catch(error){
    if(error.status===401)auth=null;
    msg(error.message+" Check your Spotify library before trying again; no automatic retry was made.",true);
  }
}));
window.addEventListener("pageshow",sync);
sync();
const callback = new URLSearchParams(window.location.search);
if(callback.has("code")||callback.has("error")||callback.has("state")){
  history.replaceState(null,"",window.location.pathname);
  perform(async()=>{
    auth=await finishSpotify({clientId:configured?clientId:"",callback,storage:sessionStorage});
    msg("Spotify connected. Choose a city or allow location to get started.");
    setTimeout(sync,Math.max(1000,auth.expiresAt-Date.now()+100));
  });
}
