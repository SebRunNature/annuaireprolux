if ("serviceWorker" in navigator) {
  window.addEventListener("load", function () {
    var s = document.currentScript || document.querySelector("script[data-sw]");
    navigator.serviceWorker.register(window.SW_URL || "/sw.js").catch(function () {});
  });
}
