export const DASHBOARD_BY_ROLE = {
  admin: "/admin-dashboard",
  student: "/student-dashboard",
  restaurant_partner: "/restaurant-dashboard",
  event_organizer: "/event-dashboard",
};

export function getDashboardPath(role) {
  return DASHBOARD_BY_ROLE[role] || "/";
}

export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    return null;
  }
}

export function clearSession() {
  try {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
  } catch {
    // Ignore storage failures in non-browser contexts.
  }
}

function decodeBase64Url(value) {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/");
  const padLength = (4 - (padded.length % 4)) % 4;
  const normalized = padded + "=".repeat(padLength);
  if (typeof atob === "function") {
    return atob(normalized);
  }
  return Buffer.from(normalized, "base64").toString("utf-8");
}

export function isTokenExpired(token, nowSeconds = Math.floor(Date.now() / 1000)) {
  if (!token || typeof token !== "string") return true;
  const parts = token.split(".");
  if (parts.length !== 3) return false;
  try {
    const payload = JSON.parse(decodeBase64Url(parts[1]));
    if (typeof payload.exp !== "number") return false;
    return payload.exp <= nowSeconds;
  } catch {
    return true;
  }
}

export function hasValidSession(allowedRoles = null) {
  let token = null;
  try {
    token = localStorage.getItem("access_token");
  } catch {
    return false;
  }
  const user = getStoredUser();
  if (!token || !user || isTokenExpired(token)) {
    return false;
  }
  if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
    return allowedRoles.includes(user.role);
  }
  return Boolean(user.role);
}
