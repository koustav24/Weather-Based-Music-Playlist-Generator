import assert from "node:assert/strict";
import crypto from "node:crypto";
import {beginSpotify, REDIRECT} from "./core.js";

class MockNode {
  constructor() { this.children=[]; this.listeners={}; this.classList={toggle(){}}; }
  addEventListener(name,fn) { this.listeners[name]=fn; }
  querySelectorAll(tag) { return this.children.filter(x=>x.tag===tag); }
  replaceChildren(...nodes) { this.children=nodes; }
  append(...nodes) { this.children.push(...nodes); }
}
const ids=["device","city-form","city","city-search","city-results","weather","connect","disconnect","preview","create","spotify-status","tracks","result","status"];
const dom=Object.fromEntries(ids.map(id=>[id,new MockNode()]));
const spotifyId="b".repeat(32), listId="p".repeat(22), trackId="z".repeat(22);
const data=new Map();
const store={setItem:(k,v)=>data.set(k,v),getItem:(k)=>data.get(k)??null,removeItem:k=>data.delete(k)};
const req=await beginSpotify({clientId:spotifyId,storage:store,crypto:crypto.webcrypto});
globalThis.sessionStorage=store;
globalThis.document={getElementById:id=>dom[id],querySelector(){return {content:spotifyId}},createElement(tag){const el=new MockNode();el.tag=tag;return el;},createTextNode(text){return text}};
const testLocation=new URL(REDIRECT);
testLocation.searchParams.set("code","mock");
testLocation.searchParams.set("state",req.searchParams.get("state"));
globalThis.window={location:testLocation,addEventListener(){},crypto:crypto.webcrypto};
globalThis.history={replaceState(_a,_b,p){testLocation.pathname=p;testLocation.search=""}};
Object.defineProperty(globalThis,"navigator",{value:{geolocation:{getCurrentPosition(ok){ok({coords:{latitude:12.34345,longitude:56.7891}})}}},configurable:true});
const operations=[];
globalThis.fetch=async(u,opts={})=>{
  const url=new URL(u);operations.push([url,opts.method??"GET"]);
  const body=url.hostname==="accounts.spotify.com"?{access_token:"mock",expires_in:3600,scope:"playlist-modify-private"}:
    url.hostname==="geocoding-api.open-meteo.com"?{results:[{name:"Delhi",admin1:"Delhi",country:"India",latitude:28.61,longitude:77.22}]}:
    url.hostname==="api.open-meteo.com"?{current:{time:"2026-01-01T09:00",temperature_2m:23,weather_code:61}}:
    url.pathname==="/v1/search"?{tracks:{items:[{name:"Dil",uri:"spotify:track:"+trackId,artists:[{name:"Arijit Singh"}],duration_ms:180000,popularity:50}]}}:
    url.pathname==="/v1/me/playlists"?{id:listId}:
    url.pathname==="/v1/playlists/"+listId+"/items"?{snapshot_id:"mock"}:null;
  assert.ok(body,"Unsupported mock request: "+url);
  return new Response(JSON.stringify(body),{status:opts.method==="POST"&&url.hostname==="api.spotify.com"?201:200});
};
globalThis.setTimeout=()=>0;
await import("./live.js");
await new Promise(resolve=>setImmediate(resolve));
assert.equal(operations.filter(([u])=>u.hostname==="api.spotify.com").length,0);
assert.equal(testLocation.search,"");assert.equal(data.size,0);
assert.equal(dom.create.disabled,true);assert.match(dom["spotify-status"].textContent,/connected/i);
await dom.device.listeners.click();
assert.equal(operations.find(([u])=>u.hostname==="api.open-meteo.com")[0].searchParams.get("latitude"),"12.3");
dom.city.value="Delhi";
await dom["city-form"].listeners.submit({preventDefault(){}});
assert.equal(dom["city-results"].children.length,1);
await dom["city-results"].children[0].listeners.click();
assert.equal(dom.weather.hidden,false);assert.equal(dom.create.disabled,true);
await dom.preview.listeners.click();
assert.equal(dom.tracks.children.length,1);
const writes=()=>operations.filter(([u,m])=>u.hostname==="api.spotify.com"&&m==="POST").length;
assert.equal(writes(),0);assert.equal(dom.create.disabled,false);
await dom.create.listeners.click();
assert.equal(writes(),2);
assert.equal(dom.create.disabled,true);assert.match(dom.result.children[0].textContent,/Private playlist created/);
await dom.create.listeners.click();assert.equal(writes(),2);
dom.disconnect.listeners.click();assert.equal(dom.preview.disabled,true);
console.log("PASS browser controller mock: callback, manual and rounded location, preview first, no write before consent click, two mock POSTs, no duplicate, disconnect.");
