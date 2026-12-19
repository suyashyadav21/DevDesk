/**
 * API client for DevDesk local backend with automatic CSRF header injection.
 */

function getCsrfToken() {
  const meta = document.querySelector('meta[name="devdesk-csrf"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

async function request(method, path, body = undefined) {
  const headers = {
    Accept: "application/json",
  };
  if (method !== "GET" && method !== "HEAD") {
    headers["X-DevDesk-CSRF"] = getCsrfToken();
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
  });

  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }

  if (!res.ok) {
    const err = new Error((data && data.error) || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  get: (path) => request("GET", path),
  post: (path, body) => request("POST", path, body),
  patch: (path, body) => request("PATCH", path, body),
  delete: (path) => request("DELETE", path),
};
