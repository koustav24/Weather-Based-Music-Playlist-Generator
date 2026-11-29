const button = document.querySelector("#locate");
const form = document.querySelector("#geo");
const statusLine = document.querySelector("#status");
button.addEventListener("click", () => {
  const fallback = () => {
    statusLine.textContent = "Location unavailable. Enter your city above.";
    button.disabled = false;
    document.querySelector("#city").focus();
  };
  if (!navigator.geolocation) return fallback();
  button.disabled = true;
  statusLine.textContent = "Finding your location…";
  navigator.geolocation.getCurrentPosition(({coords}) => {
    form.elements.lat.value = coords.latitude;
    form.elements.lon.value = coords.longitude;
    form.requestSubmit();
  }, fallback, {timeout: 10000, maximumAge: 60000});
});
