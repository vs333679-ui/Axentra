/**
 * AXENTRA - Centralized API Configuration
 * 
 * Automatically selects the appropriate backend API base URL:
 * - Local development: http://127.0.0.1:5000
 * - Production (GitHub Pages / Live): Render backend URL
 * 
 * You can override the production URL dynamically by:
 * 1. Setting DEFAULT_PROD_API_URL below, OR
 * 2. In browser console: localStorage.setItem("AXENTRA_API_URL", "https://your-service.onrender.com")
 */

(function () {
  // Local Flask server
  var LOCAL_API_URL = "http://127.0.0.1:5000";

  // Production Render Web Service URL
  // Update this once your Render service is created
  var DEFAULT_PROD_API_URL = "https://axentra-backend.onrender.com";

  function resolveApiUrl() {
    // 1. Explicit window override
    if (window.AXENTRA_CUSTOM_API_URL) {
      return String(window.AXENTRA_CUSTOM_API_URL).replace(/\/+$/, "");
    }

    // 2. LocalStorage override
    try {
      var stored = localStorage.getItem("AXENTRA_API_URL");
      if (stored && typeof stored === "string" && stored.trim()) {
        return stored.trim().replace(/\/+$/, "");
      }
    } catch (_) {}

    // 3. Localhost vs Remote environment detection
    var hostname = window.location.hostname;
    var isLocal =
      hostname === "localhost" ||
      hostname === "127.0.0.1" ||
      hostname === "" ||
      window.location.protocol === "file:";

    if (isLocal) {
      return LOCAL_API_URL;
    }

    return DEFAULT_PROD_API_URL;
  }

  var apiUrl = resolveApiUrl();
  window.AXENTRA_API_URL = apiUrl;
  window.getAxentraApiUrl = function () {
    return resolveApiUrl();
  };

  console.log("[AXENTRA] Active API Base URL:", apiUrl);
})();
