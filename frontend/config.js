/**
 * API base URL for this site (no UI — set before deploy).
 * After a successful sign-in, the same URL is also stored in localStorage.
 * Production: use your HTTPS API origin, e.g. https://your-api.onrender.com
 */
window.PRINT_TRACKING_API_BASE_DEFAULT = "http://127.0.0.1:8000";
window.PRINT_TRACKING_API_BASE =
  window.PRINT_TRACKING_API_BASE || window.PRINT_TRACKING_API_BASE_DEFAULT;
