// Local-only browser check. Tokens and passwords stay in process memory.
import fs from "node:fs";
import path from "node:path";

const backendRoot = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(backendRoot, "..");
const out = path.join(backendRoot, "evaluation_reports", "demo");
const base = process.env.CAMPUSSAVER_DEMO_API_URL || "http://127.0.0.1:8002";
const frontend = process.env.CAMPUSSAVER_DEMO_FRONTEND_URL || "http://127.0.0.1:5176";
const cdp = process.env.CAMPUSSAVER_CDP_URL || "http://127.0.0.1:9222";

function readEnv(file) {
  return Object.fromEntries(fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map((line) => {
    const split = line.indexOf("=");
    const raw = line.slice(split + 1);
    return [line.slice(0, split), raw.startsWith('"') ? JSON.parse(raw) : raw];
  }));
}

const env = readEnv(path.join(backendRoot, ".env.demo"));
const roles = [
  ["student_cold", "/student-dashboard", "Student food discovery"],
  ["student_personalized", "/student-recommendations", "Recommended for you"],
  ["restaurant_north", "/restaurant-dashboard", "Restaurant partner"],
  ["restaurant_north", "/restaurant/demand", "Demand forecast"],
  ["restaurant_north", "/restaurant/surplus", "Surplus forecast"],
  ["restaurant_north", "/restaurant/waste", "Food rescue"],
  ["organizer", "/events/2", "Vegetarian Student Society Mixer"],
  ["admin", "/admin/analytics", "Admin intelligence"],
];

const users = {};
for (const [key, passwordEnv] of [
  ["student_cold", "DEMO_STUDENT_COLD_PASSWORD"],
  ["student_personalized", "DEMO_STUDENT_PERSONALIZED_PASSWORD"],
  ["restaurant_north", "DEMO_RESTAURANT_NORTH_PASSWORD"],
  ["organizer", "DEMO_ORGANIZER_PASSWORD"],
  ["admin", "DEMO_ADMIN_PASSWORD"],
]) {
  const response = await fetch(`${base}/auth/login`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ email: env[`DEMO_${key.toUpperCase()}_EMAIL`] || ({
      student_cold: "demo.student.cold@campussaver.example",
      student_personalized: "demo.student.personalized@campussaver.example",
      restaurant_north: "demo.restaurant.north@campussaver.example",
      organizer: "demo.organizer@campussaver.example", admin: "demo.admin@campussaver.example",
    })[key], password: env[passwordEnv] }),
  });
  if (!response.ok) throw new Error(`Configured demo login failed for ${key}: HTTP ${response.status}`);
  users[key] = await response.json();
}

const targets = await (await fetch(`${cdp}/json/list`)).json();
const target = targets.find((item) => item.type === "page" && item.url.startsWith("http://127.0.0.1:"));
if (!target) throw new Error("No local page is open in the configured browser session");
const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { socket.addEventListener("open", resolve, { once: true }); socket.addEventListener("error", reject, { once: true }); });
let commandId = 0;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    message.error ? reject(new Error(message.error.message)) : resolve(message.result);
  }
});
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++commandId;
  pending.set(id, { resolve, reject });
  socket.send(JSON.stringify({ id, method, params }));
  setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error(`CDP timed out at ${method}`)); } }, 15000).unref();
});
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
await send("Page.enable");
await send("Runtime.enable");
await send("Page.navigate", { url: frontend });
await wait(1200);

async function evaluate(expression) {
  const value = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (value.exceptionDetails) throw new Error("Browser page script failed");
  return value.result?.value;
}

const results = [];
for (const [key, route, expectedText] of roles) {
  const { access_token: token, user } = users[key];
  await evaluate(`localStorage.setItem("access_token", ${JSON.stringify(token)}); localStorage.setItem("user", ${JSON.stringify(JSON.stringify(user))}); location.href=${JSON.stringify(frontend + route)}; true`);
  await wait(1800);
  const page = await evaluate(`({url:location.pathname,text:document.body.innerText.slice(0,12000),width:document.documentElement.scrollWidth,viewport:innerWidth})`);
  const pass = page.url === route && page.text.includes(expectedText);
  results.push({ role: user.role, route, pass, expected_text_found: page.text.includes(expectedText), horizontal_overflow: page.width > page.viewport });
  if (!pass) results.at(-1).error = "Expected dashboard content was not visible";
  if (route === "/student-dashboard") {
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await wait(300);
    const mobile = await evaluate(`({width:document.documentElement.scrollWidth,viewport:innerWidth,text:document.body.innerText.slice(0,2000)})`);
    results.at(-1).mobile_horizontal_overflow = mobile.width > mobile.viewport;
    await send("Emulation.clearDeviceMetricsOverride");
  }
}
await send("Page.navigate", { url: frontend });
await wait(800);
const home = await evaluate(`({text:document.body.innerText,width:document.documentElement.scrollWidth,viewport:innerWidth})`);
results.push({ role: "public", route: "/", pass: home.text.includes("Login") && home.text.includes("Register"), horizontal_overflow: home.width > home.viewport });
const report = { frontend, api: base, browser: "Microsoft Edge headless Chromium", roles: results,
  status: results.every((row) => row.pass && !row.horizontal_overflow && !row.mobile_horizontal_overflow) ? "passed" : "failed",
  visual_checks: ["role-specific dashboard content", "public Login/Register controls", "mobile 390px horizontal overflow"] };
fs.mkdirSync(out, { recursive: true });
fs.writeFileSync(path.join(out, "phase3-browser-verification.json"), `${JSON.stringify(report, null, 2)}\n`);
socket.close();
console.log(JSON.stringify({ status: report.status, pages_passed: `${results.filter((row) => row.pass).length}/${results.length}`, report: "evaluation_reports/demo/phase3-browser-verification.json" }, null, 2));
process.exitCode = report.status === "passed" ? 0 : 1;
