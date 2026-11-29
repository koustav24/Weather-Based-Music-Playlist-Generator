import assert from "node:assert/strict";
import crypto from "node:crypto";
import {beginSpotify, finishSpotify, REDIRECT, findCity, getWeather, previewTracks, createPlaylist} from "./core.js";
const id="a".repeat(32), data=new Map();
const storage={setItem:(k,v)=>data.set(k,v),getItem:k=>data.get(k)??null,removeItem:k=>data.delete(k)};
const go=await beginSpotify({clientId:id,storage,crypto:crypto.webcrypto});
assert.equal(go.hostname,"accounts.spotify.com");
assert.equal(go.searchParams.get("scope"),"playlist-modify-private");
assert.equal(go.searchParams.get("redirect_uri"),REDIRECT);
assert.equal(go.searchParams.get("code_challenge_method"),"S256");
const saved=JSON.parse([...data.values()][0]);
assert.equal(go.searchParams.get("code_challenge"),crypto.createHash("sha256").update(saved.verifier).digest("base64url"));
await assert.rejects(()=>finishSpotify({clientId:id,callback:new URLSearchParams("code=abc&state=wrong"),storage,fetcher:()=>{throw Error("fetch called")}}),/didn't match/);
assert.equal(data.size,0);
const go2=await beginSpotify({clientId:id,storage,crypto:crypto.webcrypto});
const mock=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json"}});
const auth=await finishSpotify({clientId:id,callback:new URLSearchParams({code:"fake",state:go2.searchParams.get("state")}),storage,fetcher:async(endpoint,req)=>{
  assert.equal(endpoint,"https://accounts.spotify.com/api/token");assert.equal(req.method,"POST");
  assert.equal(req.body.get("client_secret"),null);assert.equal(req.body.get("redirect_uri"),REDIRECT);
  assert.equal(req.body.get("grant_type"),"authorization_code");
  return mock({access_token:"fake-memory-token",scope:"playlist-modify-private",expires_in:3600,refresh_token:"ignored"});
}});
assert.equal(data.size,0);assert.equal(auth.token,"fake-memory-token");assert.ok(auth.expiresAt>Date.now());assert.equal(auth.refresh_token,undefined);
const cities=await findCity("Delhi",async u=>{
  assert.equal(u.searchParams.get("count"),"5");assert.equal(u.searchParams.get("name"),"Delhi");
  return mock({results:[{name:"Delhi",admin1:"Delhi",country:"India",latitude:28.612345,longitude:77.212345}]});
});
assert.deepEqual(cities.map(c=>c.label),["Delhi, India"]);
const weather=await getWeather(cities[0],async u=>{
  assert.equal(u.searchParams.get("latitude"),"28.6");assert.equal(u.searchParams.get("longitude"),"77.2");
  assert.equal(u.hostname,"api.open-meteo.com");
  return mock({current:{weather_code:61,temperature_2m:24,cloud_cover:80,precipitation:1.1}});
});
assert.equal(weather.mood,"romantic");assert.equal(weather.latitude,undefined);
const track=(suffix,name,artist,popularity,duration_ms=180000)=>({uri:"spotify:track:"+suffix.repeat(22),name,artists:[{name:artist}],album:{name:"Example"},popularity,duration_ms});
const catalog=[track("a","One","Arijit Singh",80),track("b","one","Arijit Singh",99),track("c","A song","Another Artist",99),track("d","Do Dil","Unknown",85,540000),track("e","Some song","Shreya Ghoshal",undefined)];
let searches=0;
const output=await previewTracks(weather,"abc",async(u,opts)=>{
  assert.equal(u.pathname,"/v1/search");assert.equal(u.searchParams.get("limit"),"10");assert.equal(u.searchParams.get("market"),"IN");
  assert.equal(opts.headers.Authorization,"Bearer abc");searches++;
  return mock({tracks:{items:catalog}});
});
assert.equal(searches,4);
assert.deepEqual(output.map(t=>t.uri.at(-1)),["a","d","e"]);
const plist="p".repeat(22), reqs=[];
const writeFetch=async(u,p)=>{
  reqs.push(u.pathname);assert.equal(p.method,"POST");
  const input=JSON.parse(p.body);
  if (u.pathname==="/v1/me/playlists") {assert.equal(input.public,false);return mock({id:plist},201);}
  assert.equal(u.pathname,"/v1/playlists/"+plist+"/items");
  assert.deepEqual(input.uris,output.map(t=>t.uri));
  return mock({snapshot_id:"fixture"},201);
};
let result=await createPlaylist({weather,tracks:output,token:"abc",fetcher:writeFetch});
assert.equal(result.count,3);assert.equal(reqs.length,2);
let partial=0;
result=await createPlaylist({weather,tracks:output,token:"abc",fetcher:async(u)=>{partial++;return u.pathname==="/v1/me/playlists"?mock({id:plist},201):mock({},429);}});
assert.equal(partial,2);assert.equal(result.partial,true);assert.equal(result.count,0);
let unknown=0;
await assert.rejects(()=>createPlaylist({weather,tracks:output,token:"abc",fetcher:async()=>{unknown++;throw Error("offline");}}),/offline/);
assert.equal(unknown,1);
console.log("PASS: PKCE, state mismatch blocks token fetch, scoped token, city labels, rounding and weather mapping, Spotify limit/filter/rank, private create, track add, partial success and no retry (mock only).");
