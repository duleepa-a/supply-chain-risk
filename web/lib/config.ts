/** Server settings. The browser never talks to the Python API directly. */
export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export const SESSION_COOKIE = "session";
