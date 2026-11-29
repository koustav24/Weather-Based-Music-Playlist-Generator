"use strict";
const scenes = window.WEATHER_DEMO;
const get = (id) => document.getElementById(id);
const text = (tag, value, cls = "") => {
  const el = document.createElement(tag);
  el.textContent = value;
  if (cls) el.className = cls;
  return el;
};
const buttons = new Map();

function show(scene) {
  for (const [id, button] of buttons) button.setAttribute("aria-pressed", String(id === scene.id));
  get("scene").textContent = scene.label;
  get("subtitle").textContent = scene.subtitle;
  get("mood").textContent = scene.mood;
  const metrics = [["Temperature", scene.temperature + " \u00b0C"], ["Cloud cover", scene.clouds + "%"], ["Rain", scene.rain + " mm"]];
  get("conditions").replaceChildren(...metrics.map(([label, value]) => {
    const item = document.createElement("div");
    item.append(text("dt", label), text("dd", value));
    return item;
  }));
  get("keywords").replaceChildren(...scene.keywords.map(word => text("li", word)));
  get("tracks").replaceChildren(...scene.tracks.map(track => {
    const li = document.createElement("li");
    const row = document.createElement("div");
    row.append(text("strong", track.title), text("small", track.artist));
    const duration = Math.floor(track.seconds / 60) + ":" + (track.seconds % 60).toString().padStart(2, "0");
    li.append(row, text("span", duration, "duration"));
    return li;
  }));
}

for (const scene of scenes) {
  const button = text("button", scene.label);
  button.type = "button";
  button.addEventListener("click", () => show(scene));
  buttons.set(scene.id, button);
  get("scenes").append(button);
}
show(scenes[0]);
