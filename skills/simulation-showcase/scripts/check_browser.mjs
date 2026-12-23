#!/usr/bin/env node
// Plays the simulation home page in a headless Chrome and checks what a visitor
// sees. Node standard library only.
//
// Usage: node check_browser.mjs <site folder> [--out <folder>] [--chrome <path>]
//
// Writes screenshots to --out (default: a new temporary folder, printed at the
// end), prints one PASS, WARN or FAIL line per check, and exits 1 when a check
// fails, 2 when Chrome or the page can't be opened. Chrome runs with a throwaway
// profile and opens local files; the page itself may still load web fonts.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const SCREENS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "laptop", width: 1280, height: 720 },
  { name: "phone", width: 390, height: 844, mobile: true },
];
const LONGEST = 60000; // ms; a longer story loses the visitor
const USAGE = "usage: node check_browser.mjs <site folder> [--out <folder>] [--chrome <path>]";
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

function fail(message) {
  console.error("Error: " + message);
  process.exit(2);
}

function options(argv) {
  const found = { site: null, out: null, chrome: process.env.CHROME || null };
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--out" || argv[i] === "--chrome") {
      found[argv[i].slice(2)] = argv[i + 1] || fail(argv[i] + " needs a value");
      i += 1;
    } else if (argv[i].startsWith("-") || found.site) {
      fail(USAGE);
    } else {
      found.site = argv[i];
    }
  }
  if (!found.site) { fail(USAGE); }
  return found;
}

function findChrome() {
  const names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"];
  const paths = (process.env.PATH || "").split(delimiter).flatMap((dir) => names.map((name) => join(dir, name)));
  return [
    ...paths,
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ].find((path) => existsSync(path));
}

// The DevTools protocol over a pipe: JSON messages, each ended by a zero byte.
function connect(chrome) {
  const [, , , input, output] = chrome.stdio;
  const waiting = new Map();
  const listeners = [];
  let id = 0;
  let buffer = Buffer.alloc(0);
  output.on("data", (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    for (let end = buffer.indexOf(0); end >= 0; end = buffer.indexOf(0)) {
      const message = JSON.parse(buffer.subarray(0, end).toString("utf8"));
      buffer = buffer.subarray(end + 1);
      const call = waiting.get(message.id);
      if (!call) {
        listeners.forEach((listener) => listener(message));
      } else {
        waiting.delete(message.id);
        if (message.error) {
          call.reject(new Error(call.method + ": " + message.error.message));
        } else {
          call.resolve(message.result);
        }
      }
    }
  });
  input.on("error", () => {});
  return {
    listeners,
    send(method, params = {}, sessionId = undefined) {
      id += 1;
      const call = id;
      input.write(Buffer.concat([Buffer.from(JSON.stringify({ id: call, method, params, sessionId })), Buffer.alloc(1)]));
      return new Promise((resolveCall, reject) => waiting.set(call, { method, resolve: resolveCall, reject }));
    },
  };
}

// Runs in the page from its first moment: records a finished story shown before play.
const WATCH = "(" + function () {
  window.sawFinished = false;
  function look() {
    const last = Array.from(document.querySelectorAll(".scene")).pop()?.querySelector(".cue");
    if (last && last.checkVisibility({ visibilityProperty: true })) { window.sawFinished = true; }
    if (performance.now() < 1000) { requestAnimationFrame(look); }
  }
  requestAnimationFrame(look);
} + ")()";

const STATE = "(" + function () {
  const box = (selector) => {
    const node = document.querySelector(selector);
    const rect = node && node.getBoundingClientRect();
    return rect && { top: rect.top, bottom: rect.bottom, height: rect.height };
  };
  const seen = (node) => node.checkVisibility({ visibilityProperty: true, opacityProperty: true });
  const label = document.querySelector(".stage-label");
  const command = document.querySelector(".start pre");
  const cues = Array.from(document.querySelectorAll(".scene .cue"));
  const screen = document.querySelector(".stage-screen");
  const live = document.querySelector(".cue.live");
  const inside = screen.getBoundingClientRect();
  const cue = live && live.getBoundingClientRect();
  return {
    pageWidth: document.documentElement.scrollWidth,
    screenOverflow: screen.scrollWidth - screen.clientWidth,
    liveInView: !cue || (cue.bottom <= inside.bottom + 1 && cue.bottom >= inside.top),
    liveTooTall: Boolean(cue) && cue.height > screen.clientHeight,
    labelSeen: Boolean(label) && seen(label),
    commandCut: command ? command.scrollWidth - command.clientWidth : 0,
    stage: box(".stage"),
    start: box(".start"),
    step: Array.from(document.querySelectorAll(".steps a")).findIndex((a) => a.hasAttribute("aria-current")),
    control: document.querySelector(".stage-control").textContent,
    controlHidden: document.querySelector(".stage-control").hidden,
    text: screen.innerText,
    lasting: cues.filter((c) => !c.dataset.until).length,
    lastingSeen: cues.filter((c) => !c.dataset.until && seen(c)).length,
    finished: cues.filter((c) => !c.dataset.until && c.closest(".scene") === cues.at(-1).closest(".scene")).every(seen),
  };
} + ")()";

async function openPage(browser, url, screen, setup = {}) {
  const { targetId } = await browser.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await browser.send("Target.attachToTarget", { targetId, flatten: true });
  const send = (method, params) => browser.send(method, params, sessionId);
  const errors = [];
  let loaded;
  const load = new Promise((done) => { loaded = done; });
  browser.listeners.push((message) => {
    if (message.sessionId !== sessionId) { return; }
    const { method, params } = message;
    if (method === "Page.loadEventFired") { loaded(); }
    if (method === "Runtime.exceptionThrown") {
      errors.push(params.exceptionDetails.exception?.description || params.exceptionDetails.text);
    }
    if (method === "Runtime.consoleAPICalled" && params.type === "error") {
      errors.push(params.args.map((a) => a.description || a.value).join(" "));
    }
    if (method === "Log.entryAdded" && params.entry.level === "error") {
      errors.push(params.entry.text + " " + (params.entry.url || ""));
    }
  });
  await Promise.all([send("Page.enable"), send("Runtime.enable"), send("Log.enable")]);
  await send("Emulation.setDeviceMetricsOverride", {
    width: screen.width, height: screen.height, deviceScaleFactor: 1, mobile: Boolean(screen.mobile),
  });
  await send("Emulation.setFocusEmulationEnabled", { enabled: true }); // a background tab gets no frames
  await send("Emulation.setEmulatedMedia", {
    features: [{ name: "prefers-reduced-motion", value: setup.reduced ? "reduce" : "no-preference" }],
  });
  if (setup.noScript) { await send("Emulation.setScriptExecutionDisabled", { value: true }); }
  await send("Page.addScriptToEvaluateOnNewDocument", { source: WATCH });
  await send("Page.navigate", { url });
  await Promise.race([load, sleep(15000)]);
  const page = {
    errors,
    async run(expression) {
      const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
      if (result.exceptionDetails) {
        throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
      }
      return result.result.value;
    },
    state: () => page.run(STATE),
    click: (selector) => page.run("document.querySelector(" + JSON.stringify(selector) + ").click()"),
    async shot(path, whole = false) {
      const { data } = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: whole });
      writeFileSync(path, Buffer.from(data, "base64"));
    },
    close: () => browser.send("Target.closeTarget", { targetId }),
  };
  return page;
}

function overflow(state, screen) {
  const problems = [];
  if (state.pageWidth > screen.width) {
    problems.push("page is " + state.pageWidth + "px wide in a " + screen.width + "px window");
  }
  if (state.commandCut > 1) { problems.push("the install command is cut off by " + state.commandCut + "px"); }
  if (state.screenOverflow > 1) { problems.push("stage content is " + state.screenOverflow + "px too wide"); }
  return problems;
}

async function checkScreen(browser, url, screen, out, check) {
  const page = await openPage(browser, url, screen);
  // A player that loads late still counts as started, so the flash below is reported.
  for (let i = 0; i < 20 && !(await page.run("Boolean(window.showcase)")); i += 1) { await sleep(100); }
  if (!(await page.run("Boolean(window.showcase)"))) {
    check(screen.name + ": player starts", [page.errors.join(" | ") || "showcase.js did not load"]);
    await page.close();
    return;
  }
  await sleep(1000);
  const first = await page.state();
  check(screen.name + ": starts at the problem", [
    first.step !== 0 && "step " + (first.step + 1) + " is current after 1 s",
    first.control !== "Pause" && "the control reads " + first.control,
    (await page.run("window.sawFinished")) && "the finished story showed before play",
    !first.labelSeen && "the label that says it is simulated can't be seen",
  ]);

  await page.click(".stage-control");
  const paused = (await page.state()).text;
  await sleep(1200);
  const still = await page.state();
  check(screen.name + ": pause stops the story", [
    still.text !== paused && "the text kept changing",
    still.control !== "Play" && "the control reads " + still.control,
  ]);

  const fit = [];
  const views = [];
  const tall = [];
  const { duration, steps, passing } = await page.run("({ duration: showcase.duration, steps: showcase.steps, passing: showcase.passing })");
  for (const [i, step] of steps.entries()) {
    await page.run("showcase.seek(" + (i < steps.length - 1 ? step.end - 1 : duration) + ")");
    const state = await page.state();
    fit.push(...overflow(state, screen).map((problem) => "step " + (i + 1) + ": " + problem));
    if (state.liveTooTall) { tall.push("step " + (i + 1) + ": the newest part is taller than the stage, so its top is cut"); }
    if (!state.liveInView) { views.push("step " + (i + 1) + ": the newest line is out of view"); }
    if (state.step !== i) { views.push("step " + (i + 1) + " is not marked as current"); }
    await page.shot(join(out, screen.name + "-step-" + (i + 1) + ".png"));
  }
  if (screen.name !== "laptop") {
    for (const [i, ms] of passing.entries()) {
      await page.run("showcase.seek(" + ms + ")");
      await page.shot(join(out, screen.name + "-passing-" + (i + 1) + ".png"));
    }
    await page.run("showcase.seek(" + duration + ")");
  }
  check(screen.name + ": nothing is wider than the window", fit);
  check(screen.name + ": each part fits the stage", tall, "WARN");
  check(screen.name + ": the newest line stays in view", views);

  const end = await page.state();
  const room = [];
  if (screen.mobile) {
    if (end.stage.top >= screen.height / 2) { room.push("the stage starts below the middle of the first screen"); }
    if (end.stage.height > screen.height) { room.push("the stage is taller than the window"); }
  } else {
    const bottom = Math.round(Math.max(end.stage.bottom, end.start.bottom));
    if (bottom > screen.height) {
      room.push("the stage and the action end at " + bottom + "px in a " + screen.height + "px window");
    }
  }
  check(screen.name + ": the simulation fits the first screen", room);

  // Tap the last step from where it sits on the page, as a visitor would.
  await page.run("(function () { const a = document.querySelectorAll('.steps a')[3];" +
    " a.scrollIntoView({ block: 'end' }); a.click(); })()");
  await sleep(700);
  const tapped = await page.state();
  const visible = Math.min(tapped.stage.bottom, screen.height) - Math.max(tapped.stage.top, 0);
  check(screen.name + ": a step plays in view", [
    tapped.step !== 3 && "step 4 is not current after a click",
    visible < tapped.stage.height - 2 && "only " + Math.round(visible) + "px of the stage are visible",
  ]);

  await sleep(steps[3].end - steps[3].start + 500);
  const done = await page.state();
  await sleep(1000);
  const later = await page.state();
  await page.click(".stage-control");
  await sleep(300);
  const again = await page.state();
  check(screen.name + ": ends on solved, then replays", [
    (done.control !== "Replay" || !done.finished) && "the end shows control " + done.control,
    later.text !== done.text && "the story moves after its end",
    (again.step !== 0 || again.control !== "Pause") && "Replay does not restart at the problem",
  ]);
  check(screen.name + ": no page error", page.errors);
  if (screen.name === "desktop") {
    check("story is short enough", [
      duration > LONGEST && "it runs " + Math.round(duration / 1000) + " s; cut it below " + LONGEST / 1000 + " s",
    ], "WARN");
    console.log("      story runs " + Math.round(duration / 1000) + " s; steps start at " +
      steps.map((step) => (step.start / 1000).toFixed(1) + " s").join(", "));
  }
  await page.close();
}

async function checkStill(browser, url, out, check) {
  const phone = SCREENS[2];
  const calm = await openPage(browser, url, phone, { reduced: true });
  await sleep(500);
  const before = await calm.state();
  await calm.shot(join(out, "reduced-motion.png"));
  await calm.click(".steps a");
  const first = await calm.state();
  await sleep(800);
  const same = await calm.state();
  check("reduced motion: finished story, steps still open", [
    !before.finished && "the solved state is not shown",
    !before.controlHidden && "the play control is shown",
    first.step !== 0 && "step 1 does not open",
    same.text !== first.text && "the text moves",
  ]);
  await calm.close();

  const plain = await openPage(browser, url, phone, { noScript: true });
  await sleep(300);
  const state = await plain.state();
  await plain.shot(join(out, "no-javascript.png"), true);
  check("no JavaScript: the whole story reads", [
    state.lastingSeen < state.lasting && state.lastingSeen + " of " + state.lasting + " lines are visible",
    !state.controlHidden && "a dead play control is shown",
    ...overflow(state, phone),
  ]);
  await plain.close();
}

// The other pages: only their width, at phone size, where it breaks first.
async function checkOthers(browser, site, check) {
  const phone = SCREENS[2];
  const names = readdirSync(site, { recursive: true }).map(String).filter((name) => name.endsWith(".html") && name !== "index.html");
  const wide = [];
  for (const name of names.sort()) {
    const page = await openPage(browser, pathToFileURL(join(site, name)).href, phone);
    const width = await page.run("document.documentElement.scrollWidth");
    if (width > phone.width) { wide.push(name + " is " + width + "px wide in a " + phone.width + "px window"); }
    await page.close();
  }
  check("phone: no other page is wider than the window", wide);
}

async function main() {
  const wanted = options(process.argv.slice(2));
  const home = resolve(wanted.site, "index.html");
  if (!existsSync(home)) { fail("no index.html in " + wanted.site); }
  const binary = wanted.chrome || findChrome() || fail("no Chrome or Chromium found; pass --chrome <path>");
  const out = wanted.out ? resolve(wanted.out) : mkdtempSync(join(tmpdir(), "showcase-shots-"));
  mkdirSync(out, { recursive: true });
  const profile = mkdtempSync(join(tmpdir(), "showcase-chrome-"));
  const chrome = spawn(binary, [
    "--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + profile, "--no-first-run",
    "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "about:blank",
  ], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] });
  const closed = new Promise((done) => {
    chrome.on("exit", done);
    chrome.on("error", done);
  });
  let failed = false;
  const check = (name, found, level = "FAIL") => {
    const problems = found.filter(Boolean);
    if (problems.length && level === "FAIL") { failed = true; }
    console.log((problems.length ? level : "PASS") + "  " + name + (problems.length ? ": " + problems.join("; ") : ""));
  };
  try {
    const browser = connect(chrome);
    const ready = await Promise.race([
      browser.send("Browser.getVersion"), closed.then(() => null), sleep(20000).then(() => null),
    ]);
    if (!ready) { throw new Error("Chrome did not start: " + binary); }
    const url = pathToFileURL(home).href;
    // One page at a time: Chrome may throttle frames in a tab that is not in front.
    for (const screen of SCREENS) { await checkScreen(browser, url, screen, out, check); }
    await checkStill(browser, url, out, check);
    await checkOthers(browser, resolve(wanted.site), check);
    console.log("Screenshots: " + out);
    console.log("Result: " + (failed ? "FAIL" : "PASS"));
    process.exitCode = failed ? 1 : 0;
  } catch (error) {
    console.error("Error: " + error.message);
    process.exitCode = 2;
  } finally {
    chrome.kill();
    await Promise.race([closed, sleep(5000)]);
    try {
      rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch { /* the system clears its temporary folder */ }
  }
}

await main();
process.exit();
