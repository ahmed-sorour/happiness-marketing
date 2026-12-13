/* Parity check: the prototype's server-page renderer (HM_SERVER in prototype/app.js) against the real server.py.
   Usage: node ui/tools/check_server_parity.cjs PROTOTYPE_BASE_URL SERVER_BASE_URL
   PROTOTYPE_BASE_URL serves ui/ (python3 -m http.server -d ui 8765). SERVER_BASE_URL is server.py from the same
   checkout on a fresh database (python3 server.py --db /tmp/x.sqlite3 --port 3101), so both read the same
   ui/*.html and ui/labels.json. Sends one request sequence to both and compares status, Location and body byte
   for byte; also fails if the server composition takes any compatibility fallback. Requires `playwright`. */
const http = require("http");
const { chromium } = require("playwright");

const [protoBase, serverBase] = process.argv.slice(2);
if (!protoBase || !serverBase) { console.error("usage: PROTOTYPE_BASE_URL SERVER_BASE_URL"); process.exit(2); }
const srv = new URL(serverBase);
const host = `${srv.hostname}:${srv.port}`;

function send(method, path, body) {
  return new Promise((resolve, reject) => {
    const headers = { Host: host };
    if (method === "POST") Object.assign(headers, {
      Origin: `http://${host}`, "Content-Type": "application/x-www-form-urlencoded", "Content-Length": Buffer.byteLength(body),
    });
    const req = http.request({ host: srv.hostname, port: srv.port, method, path, headers }, (res) => {
      const chunks = []; res.on("data", (c) => chunks.push(c));
      res.on("end", () => resolve({ status: res.statusCode, location: res.headers.location || "", html: Buffer.concat(chunks).toString("utf8") }));
    });
    req.on("error", reject); if (body) req.write(body); req.end();
  });
}
const form = (o) => new URLSearchParams(o).toString();

const STEPS = [
  ["GET", "/"],
  ["GET", "/brands/royal-fit-hub"],
  ["GET", "/brands/maktab-almotakhasis"],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "  حملة <b>رمضان</b> & \"Ramadan\" 's  ", brief: "سطر أول\r\nسطر ثانٍ\t<script>x</script>" })],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "إطلاق خط الملابس", brief: "محتوى مع مدربين." })],
  ["GET", "/brands/royal-fit-hub"],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "   ", brief: "ب".repeat(3001) })],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "ع".repeat(121), brief: "<i>kept</i>" })],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "abc‮def", brief: "x" })],
  ["POST", "/brands/royal-fit-hub/proposals", form({ title: "a", brief: "b", extra: "c" })],
  ["POST", "/brands/royal-fit-hub/proposals", "title=a&title=b"],
  ["POST", "/brands/royal-fit-hub/proposals", "title=%zz&brief=b"],
  ["GET", "/brands/sample-studio"],
  ["GET", "/brands/nope"],
  ["GET", "/brands/Royal-Fit-Hub"],
  ["GET", "/nothing/here?x=1"],
  ["POST", "/brands/nope/proposals", form({ title: "a", brief: "b" })],
  ["POST", "/brands/royal-fit-hub", form({ title: "a", brief: "b" })],
  ["GET", "/brands/maktab-almotakhasis?tab=1"],
];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(`${protoBase}/prototype/index.html#/`);
  await page.evaluate(() => window.HM_SERVER.reset(true));
  let failures = 0; const fallbacks = new Set();
  for (const [method, path, body] of STEPS) {
    const real = await send(method, path, body);
    const mine = await page.evaluate(([m, p, b]) => window.HM_SERVER.request(m, p, b), [method, path, body || ""]);
    mine.trace.forEach((x) => fallbacks.add(x));
    const same = real.status === mine.status && real.location === (mine.location || "") && real.html === mine.html;
    if (!same) {
      failures++;
      let i = 0; while (i < real.html.length && real.html[i] === mine.html[i]) i++;
      console.log(`FAIL ${method} ${path}: server ${real.status} ${real.location} / prototype ${mine.status} ${mine.location || ""}` +
        (real.html !== mine.html ? `\n  first difference at ${i}:\n  server:    ${JSON.stringify(real.html.slice(i, i + 120))}\n  prototype: ${JSON.stringify(mine.html.slice(i, i + 120))}` : ""));
    } else console.log(`PASS ${method} ${path} → ${real.status}${real.location ? " " + real.location : ""} (${real.html.length} chars identical)`);
  }
  // Same 404 body for an unknown brand and another tenant's brand.
  const a = await send("GET", "/brands/sample-studio"), b = await send("GET", "/brands/nope");
  console.log((a.html === b.html ? "PASS" : "FAIL") + " identical 404 for unknown and inaccessible brands");
  if (a.html !== b.html) failures++;
  console.log((fallbacks.size ? "FAIL" : "PASS") + ` fallbacks taken: ${[...fallbacks].join(", ") || "none"}`);
  if (fallbacks.size) failures++;
  // Mixed Arabic/English headings in RTL, on the real server's pages: the document is RTL, user text is
  // isolated in <bdi>, and a Latin brand name or a mixed draft title still starts at the right edge.
  const rtl = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
  for (const [p, label] of [[rtl, "desktop"], [mobile, "mobile"]]) {
    for (const path of ["/brands/royal-fit-hub", "/"]) {
      await p.goto(serverBase + path);
      const r = await p.evaluate(() => {
        const out = { dir: document.documentElement.dir, lang: document.documentElement.lang, heads: [] };
        for (const h of document.querySelectorAll("h1, h2, h3")) {
          const b = h.querySelector("bdi"); if (!b || !b.textContent.trim()) continue;
          const range = document.createRange(); range.selectNodeContents(b);
          const t = range.getBoundingClientRect(), box = h.getBoundingClientRect();
          out.heads.push({ tag: h.tagName, text: b.textContent.trim(), direction: getComputedStyle(h).direction,
            gapRight: Math.round(box.right - t.right), gapLeft: Math.round(t.left - box.left), fits: t.width <= box.width + 1 });
        }
        return out;
      });
      const ok = r.dir === "rtl" && r.lang.startsWith("ar") && r.heads.length > 0 &&
        r.heads.every((h) => h.direction === "rtl" && h.gapRight <= 2 && h.fits);
      if (!ok) failures++;
      console.log(`${ok ? "PASS" : "FAIL"} RTL headings ${label} ${path}: ` + r.heads.map((h) => `${h.tag} «${h.text}» gap-right ${h.gapRight}px`).join("; "));
    }
  }
  await browser.close();
  console.log(failures ? `${failures} FAILED` : "all identical");
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
