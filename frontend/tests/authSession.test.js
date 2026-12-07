import test from "node:test";
import assert from "node:assert/strict";
import {
  clearSession,
  getDashboardPath,
  hasValidSession,
  isTokenExpired,
} from "../src/utils/authSession.js";

function makeJwt(payload) {
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `${header}.${body}.sig`;
}

test("getDashboardPath resolves all supported user roles", () => {
  assert.equal(getDashboardPath("student"), "/student-dashboard");
  assert.equal(getDashboardPath("restaurant_partner"), "/restaurant-dashboard");
  assert.equal(getDashboardPath("event_organizer"), "/event-dashboard");
  assert.equal(getDashboardPath("admin"), "/admin-dashboard");
  assert.equal(getDashboardPath("unknown"), "/");
});

test("isTokenExpired detects expired and valid JWT payloads", () => {
  const now = 1_700_000_000;
  assert.equal(isTokenExpired(makeJwt({ exp: now - 10 }), now), true);
  assert.equal(isTokenExpired(makeJwt({ exp: now + 600 }), now), false);
  assert.equal(isTokenExpired("", now), true);
  assert.equal(isTokenExpired("not.valid-json.sig", now), true);
});

test("hasValidSession and clearSession validate role and token freshness", () => {
  const store = new Map();
  globalThis.localStorage = {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
  };

  const validToken = makeJwt({ exp: Math.floor(Date.now() / 1000) + 3600 });
  localStorage.setItem("access_token", validToken);
  localStorage.setItem("user", JSON.stringify({ role: "student", email: "a@b.com" }));

  assert.equal(hasValidSession(["student"]), true);
  assert.equal(hasValidSession(["admin"]), false);

  localStorage.setItem("access_token", makeJwt({ exp: 1000 }));
  assert.equal(hasValidSession(["student"]), false);

  clearSession();
  assert.equal(localStorage.getItem("access_token"), null);
  assert.equal(localStorage.getItem("user"), null);
});
