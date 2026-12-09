const TOKEN_PREFIX = "#token=";
const BEARER = "Bearer ";
export const NO_TOKEN_MESSAGE =
  'No access token found. Open the URL that "python3 -m runtime serve" printed, including the part after #.';

const token = location.hash.startsWith(TOKEN_PREFIX) ? location.hash.slice(TOKEN_PREFIX.length) : "";

export const hasToken = () => token !== "";

export const ENDPOINTS = Object.freeze({
  HEALTH: "/api/health",
  LAYERS: "/api/admin/layers",
  PREAPPROVALS: "/api/admin/preapprovals",
  ACCEPT: "/api/admin/accept",
  OPTIONS: "/api/options",
  DECISIONS: "/api/admin/decisions",
  PENDING_APPROVALS: "/api/approvals?status=pending",
});

const JSON_TYPE = "application/json";

export const get = (path) => request(path, {});

export const post = (path, body) => request(path, {
  method: "POST", headers: { "Content-Type": JSON_TYPE }, body: JSON.stringify(body),
});

async function request(path, init) {
  if (!hasToken()) throw new Error(NO_TOKEN_MESSAGE);
  const headers = { ...init.headers, Authorization: BEARER + token };
  const response = await fetch(path, { ...init, headers });
  let body = null;
  try { body = await response.json(); } catch (e) { /* non-JSON error body */ }
  if (!response.ok) throw new Error((body && body.error) || `Request failed (${response.status})`);
  return body;
}
