#!/usr/bin/env node
/**
 * Full-page screenshot + element-rect dump of a URL through headless Chrome
 * (Chrome DevTools Protocol over Node's built-in WebSocket; nothing to install).
 * Used to compare the rebuilt page with the live Webflow page, section by
 * section, at desktop and phone width.
 *
 * Usage: node scripts/cdp-shot.mjs <url> <width> <out-prefix> [height=900]
 *   writes <out-prefix>.png and <out-prefix>.rects.json
 *
 * To make two renders comparable it: scrolls the whole page (so scroll-in
 * interactions and lazy images fire), stops the long-timer autoplay
 * sliders (webflow.js uses setTimeout, ours setInterval), freezes videos, and hides third-party floating widgets.
 */
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const [url, widthArg, prefix, heightArg] = process.argv.slice(2);
if (!url || !widthArg || !prefix) {
  console.error("usage: node scripts/cdp-shot.mjs <url> <width> <out-prefix> [height]");
  process.exit(1);
}
const width = Number(widthArg);
const height = Number(heightArg || 900);
const mobile = width < 600;
const CHROME = process.env.CHROME || "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const port = 9300 + Math.floor(Math.random() * 500);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "cdp-"));
const chrome = spawn(CHROME, [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  "--hide-scrollbars", "--no-first-run", "--disable-gpu", "--mute-audio", "--autoplay-policy=no-user-gesture-required",
  "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function getTarget() {
  for (let i = 0; i < 60; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) return page;
    } catch {}
    await sleep(250);
  }
  throw new Error("Chrome did not start");
}
const target = await getTarget();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pending = new Map();
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) {
    pending.get(msg.id)(msg);
    pending.delete(msg.id);
  }
};
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const i = ++id;
    pending.set(i, (msg) => (msg.error ? reject(new Error(method + ": " + JSON.stringify(msg.error))) : resolve(msg.result)));
    ws.send(JSON.stringify({ id: i, method, params }));
  });
const evaluate = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 400));
  return r.result.value;
};

try {
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
  if (mobile) await send("Emulation.setUserAgentOverride", { userAgent: "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36" });
  // Before any page script: no long autoplay timers (doctor slider), so both renders sit on slide 1.
  await send("Page.addScriptToEvaluateOnNewDocument", {
    source: `(() => { const si = window.setInterval, st = window.setTimeout; window.setInterval = (fn, ms, ...a) => (ms >= 5000 ? 0 : si(fn, ms, ...a)); window.setTimeout = (fn, ms, ...a) => (ms >= 5000 ? 0 : st(fn, ms, ...a)); })();`,
  });
  await send("Page.navigate", { url });
  await sleep(4000);
  await evaluate(`(() => { const s = document.createElement('style'); s.textContent = 'video{visibility:hidden!important} #floatingEstimator,#televet-widget-iframe,[id^="userway"],.uwy,.userway_buttons_wrapper,iframe[src*="userway"]{display:none!important}'; document.head.appendChild(s); })()`);
  const total = await evaluate("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)");
  for (let y = 0; y <= total; y += Math.round(height * 0.6)) {
    await evaluate(`window.scrollTo(0, ${y})`);
    await sleep(350);
  }
  await evaluate("window.scrollTo(0, 0)");
  await sleep(3000);
  const full = await evaluate("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)");
  // Element rects: every element in <body> with a class, keyed by tag + classes + nth-of-type path depth.
  const rects = await evaluate(`(() => {
    const out = [];
    const walk = (el, path) => {
      let i = 0;
      for (const c of el.children) {
        if (['SCRIPT','STYLE','NOSCRIPT','LINK','META'].includes(c.tagName)) continue;
        i++;
        const cls = [...c.classList].filter((k) => !['w--current','is-revealed','w-dyn-bind-empty'].includes(k)).join('.');
        const key = path + '/' + c.tagName.toLowerCase() + (cls ? '.' + cls : '') + '[' + i + ']';
        const r = c.getBoundingClientRect();
        const cs = getComputedStyle(c);
        out.push({ key, x: Math.round(r.x * 10) / 10, y: Math.round((r.y + scrollY) * 10) / 10, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10,
          display: cs.display, color: cs.color, bg: cs.backgroundColor, fs: cs.fontSize, ff: cs.fontFamily.slice(0, 30), fw: cs.fontWeight, op: cs.opacity });
        walk(c, key);
      }
    };
    walk(document.body, '');
    return out;
  })()`);
  fs.writeFileSync(prefix + ".rects.json", JSON.stringify(rects));
  const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width, height: full, scale: 1 } });
  fs.writeFileSync(prefix + ".png", Buffer.from(shot.data, "base64"));
  console.log(`${prefix}: ${width}x${full}, ${rects.length} elements`);
} finally {
  ws.close();
  chrome.kill();
  await sleep(300);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}
