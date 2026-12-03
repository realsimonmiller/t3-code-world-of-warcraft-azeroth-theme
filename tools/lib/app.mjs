// Headless Chrome signed in to a demo instance, with views that leave the page ready to shoot.

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright-core";
import { environmentId, pairingUrl, threads, t3Background, t3Try } from "./instance.mjs";
import { leakPatterns, pageTextInPage, privateRules, scrubInPage } from "./privacy.mjs";

export const CHROME = process.env.CHROME_PATH ?? "/usr/bin/google-chrome";
const STATE_WORDS = "Working|Connecting|Waiting|Approval|Input|Request|Limited|Failed|Woke|Done|Completed|Cancelled|Interrupted|Idle";

export const VIEWS = [
  "new",
  "thread",
  "rich",
  "plain",
  "failed",
  "panels",
  "menu",
  "settings",
  "settings-appearance",
  "dialog",
  "tooltip",
  "palette",
  "sidebar-variants",
  "input",
  "approval",
];

// Write a 1600 px wide JPG beside a PNG (agents read the small one).
export function smallJpg(png) {
  const jpg = png.replace(/\.png$/, ".jpg");
  execFileSync("magick", [png, "-resize", "1600x>", "-quality", "85", jpg]);
  return jpg;
}

export async function openApp(L, server, { width = 1600, height = 1000, scale = 2, colorScheme = "dark", reducedMotion = "no-preference" } = {}) {
  const browser = await chromium.launch({ executablePath: CHROME, ignoreDefaultArgs: ["--hide-scrollbars"] });
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, colorScheme, reducedMotion });
  await context.addInitScript(scrubInPage, privateRules());
  // When did T3 hand the theme image to CSS? (ms since this document started loading)
  await context.addInitScript(() => {
    const timer = setInterval(() => {
      if (document.documentElement?.style.getPropertyValue("--theme-background-image")) {
        window.__t3ImageAt = Math.round(performance.now());
        clearInterval(timer);
      }
    }, 10);
  });
  const page = await context.newPage();
  const leaks = leakPatterns().map(([s, f]) => new RegExp(s, f));
  const th = threads(L);
  const env = environmentId(L);
  const settle = (ms = 1500) => page.waitForTimeout(ms);

  await page.goto(pairingUrl(L));
  await page.waitForURL((u) => !u.pathname.startsWith("/pair"), { timeout: 45_000 });
  await page.waitForSelector("[data-thread-item]", { timeout: 45_000 });
  const startUrl = `${server.base}/`;

  const threadUrl = (role) => {
    if (!th[role]) throw new Error(`This instance has no seeded "${role}" thread.`);
    return `${server.base}/${env}/${encodeURIComponent(th[role].id)}`;
  };
  const toggle = (name) => page.getByRole("button", { name, exact: true }).first();
  const setPanel = async (name, on) => {
    const t = toggle(name);
    if (!(await t.count())) return;
    if (((await t.getAttribute("aria-pressed")) === "true") !== on) {
      await t.click();
      await page.waitForTimeout(400);
    }
  };
  const closeOverlays = async () => {
    for (let i = 0; i < 3; i++) await page.keyboard.press("Escape").catch(() => {});
  };

  let shownRole = null;
  const openThread = async (role) => {
    shownRole = role;
    await page.goto(threadUrl(role));
    await page.waitForSelector('[data-message-role="assistant"], [data-timeline-row-kind]', { timeout: 30_000 });
    // T3 may have moved it to the collapsed Settled shelf; bring it back.
    const unsettle = page.getByText("Un-settle", { exact: true });
    if (await unsettle.isVisible().catch(() => false)) await unsettle.click().catch(() => {});
    await settle(1200);
  };
  const basicThread = async (role) => {
    await openThread(role);
    await setPanel("Toggle thread details panel", true);
    await setPanel("Toggle terminal drawer", false);
    await setPanel("Toggle right panel", false);
    await page.mouse.move(5, height - 5);
    await settle();
  };

  // A real pending request (input or approval) only lives while the server runs, so make one
  // on demand by sending the waiting thread a new turn. Costs one small agent turn per server start.
  const ensurePending = async (role, message, selector) => {
    await openThread(role);
    if (await page.locator(selector).first().isVisible().catch(() => false)) return;
    t3Background(L, ["thread", "send", th[role].id, message]);
    await page.waitForSelector(selector, { timeout: 120_000 });
    await settle(1500);
  };
  // Questions and approval requests both sit in a banner on top of the composer.
  const PENDING = '[data-slot="composer-banner"], [data-pending-user-input-toggle], [data-v2-item-type="approval_request"]';

  const views = {
    async new() {
      shownRole = null;
      await closeOverlays();
      await page.goto(startUrl);
      await page.waitForSelector("[data-thread-item]", { timeout: 30_000 });
      await page.mouse.move(5, height - 5);
      await settle(2000);
    },
    async thread() {
      await basicThread("edit");
      await page.locator(".messages-timeline-scroll").first().evaluate((el) => (el.scrollTop = el.scrollHeight)).catch(() => {});
      await settle(600);
    },
    // Two shots: the top of the reply (headings, lists, table) and its end (blockquote, code).
    async rich(snap) {
      await basicThread("rich");
      const scroller = page.locator(".messages-timeline-scroll").first();
      // the reply's heading 200 px from the top: T3 keeps the list pinned to its end against scrollTop, so wheel
      // up as a person would, then hide the "Scroll to end" button that wheeling brings up
      await page.mouse.move(900, 500);
      for (let i = 0; i < 30; i++) {
        const off = await page.evaluate(() => { const h = [...document.querySelectorAll(".chat-markdown h2")].pop(); return h ? Math.round(h.getBoundingClientRect().top - 200) : null; });
        if (off === null || off >= -4) break;
        await page.mouse.wheel(0, Math.max(off, -400));
        await page.waitForTimeout(250);
      }
      await page.evaluate(() => { for (const b of document.querySelectorAll("button")) if (/^\s*Scroll to end\s*$/.test(b.innerText)) b.style.visibility = "hidden"; });
      await page.mouse.move(5, height - 5);
      await settle(700);
      if (snap) {
        await snap("rich");
        await scroller.evaluate((el) => (el.scrollTop = el.scrollHeight));
        await settle(700);
        await snap("rich-end");
        await scroller.evaluate((el) => (el.scrollTop = 0));
      }
    },
    async plain() {
      await basicThread("plain");
    },
    async failed() {
      await basicThread("failed");
    },
    async panels() {
      await basicThread("edit");
      await setPanel("Toggle terminal drawer", true);
      await setPanel("Toggle right panel", true);
      await settle(800);
      const panel = page.locator('[data-workspace-area="panel"]');
      const diff = panel.getByText("Diff", { exact: true }).first();
      if (await diff.isVisible().catch(() => false)) await diff.click();
      await settle(1500);
      await panel.getByText("forecast.ts").first().click({ timeout: 8000 }).catch(() => {});
      await settle(1500);
      await waitForDemoShell(L);
      const term = page.locator("[data-thread-terminal-drawer] .xterm, [data-thread-terminal-drawer] canvas").first();
      await term.click().catch(() => {});
      await page.keyboard.type("clear; git status --short\n");
      await page.mouse.move(5, height - 5);
      await settle(2000);
    },
    async menu() {
      await basicThread("edit");
      await page.locator("[data-chat-provider-model-picker]").first().click();
      await page.waitForSelector('[data-slot="popover-popup"], [data-slot="menu-popup"]', { timeout: 10_000 });
      await settle(800);
    },
    async settings() {
      await closeOverlays();
      await page.goto(`${server.base}/settings/general`);
      await page.waitForSelector("[data-settings-page-scroll], [data-slot='switch']", { timeout: 30_000 });
      await settle(2000);
    },
    async "settings-appearance"() {
      await closeOverlays();
      await page.goto(`${server.base}/settings/appearance`);
      await page.waitForSelector("[data-settings-page-scroll], [data-slot='switch'], [data-slot='select-trigger']", { timeout: 30_000 });
      await settle(2000);
    },
    // Two shots. "dialog-alert": the delete confirmation (alert-dialog-popup), opened from the
    // thread actions menu and cancelled with Escape. "dialog": Settings > Appearance > Add theme,
    // a dialog-popup nested in the settings modal (itself a dialog-popup).
    async dialog(snap) {
      await basicThread("edit");
      await page.getByRole("button", { name: /^Thread actions for / }).first().click();
      await page.getByRole("menuitem", { name: /^Delete/ }).first().click();
      await page.waitForSelector('[data-slot="alert-dialog-popup"]', { timeout: 10_000 });
      await settle(700);
      await snap("dialog-alert");
      await page.keyboard.press("Escape");
      await page.waitForSelector('[data-slot="alert-dialog-popup"]', { state: "detached", timeout: 10_000 });
      await views["settings-appearance"]();
      await page.getByRole("button", { name: "Add theme", exact: true }).first().click();
      await page.waitForFunction(() => document.querySelectorAll('[data-slot="dialog-popup"]').length >= 2, null, { timeout: 10_000 });
      await settle(900);
      await snap("dialog");
      await closeOverlays();
    },
    async tooltip() {
      await basicThread("edit");
      await page.getByRole("button", { name: "Toggle terminal drawer", exact: true }).first().hover();
      await page.waitForSelector('[data-slot="tooltip-popup"]', { timeout: 10_000 });
      await settle(600);
    },
    async palette() {
      await basicThread("edit");
      await page.keyboard.press("Control+k");
      await page.waitForSelector('[data-slot="command-dialog-popup"]', { timeout: 10_000 });
      await settle(800);
    },
    // Several shots: the default card rows, then the Labs "boring sidebar" with folder rows
    // and with multiline rows. Restores the settings afterwards.
    async "sidebar-variants"(snap) {
      await basicThread("edit");
      await snap("sidebar-cards");
      const labs = async () => {
        await page.goto(`${server.base}/settings/labs`);
        await page.waitForSelector('[data-slot="switch"]', { timeout: 30_000 });
        await settle(800);
      };
      // The switch in the nearest block around the label text.
      const setSwitch = async (label, on) => {
        const handle = await page.evaluateHandle((label) => {
          const direct = document.querySelector(`[data-slot="switch"][aria-label="${label}"]`);
          if (direct) return direct;
          const hits = [...document.querySelectorAll("body *")].filter((e) => e.children.length === 0 && e.textContent.trim().startsWith(label));
          for (const t of hits) {
            let p = t;
            while (p && !p.querySelector?.('[data-slot="switch"]')) p = p.parentElement;
            if (p) return p.querySelector('[data-slot="switch"]');
          }
          return null;
        }, label);
        const sw = handle.asElement();
        if (!sw) return false;
        const cur = (await sw.getAttribute("aria-checked")) === "true" || (await sw.getAttribute("data-checked")) !== null;
        if (cur !== on) await sw.click();
        await settle(600);
        return true;
      };
      await labs();
      if (!(await setSwitch("Boring sidebar", true))) throw new Error("No Boring sidebar switch in Labs");
      await basicThread("edit");
      await snap("sidebar-boring");
      // Labs shows "Two-line folder rows" once the boring sidebar is on.
      await labs();
      if (await setSwitch("Two-line folder rows", true)) {
        await basicThread("edit");
        await snap("sidebar-boring-two-line");
        await labs();
        await setSwitch("Two-line folder rows", false);
      }
      await setSwitch("Boring sidebar", false);
      await basicThread("edit");
    },
    async input() {
      await ensurePending(
        "input",
        "Use your AskUserQuestion tool now to ask me one multiple-choice question: should forecasts default to Celsius or Fahrenheit? Offer exactly those two options, then wait.",
        PENDING,
      );
      await setPanel("Toggle terminal drawer", false);
      await setPanel("Toggle right panel", false);
    },
    async approval() {
      if (!th.approval) throw new Error("This instance's template has no approval thread (reseed with the current setup).");
      await ensurePending("approval", "Create the file NOTES.md containing the single line: Forecasts are in Fahrenheit. Use your Write tool.", PENDING);
      await setPanel("Toggle terminal drawer", false);
      await setPanel("Toggle right panel", false);
    },
  };

  // Pretend the shown thread's sidebar row is in a state, such as "Working" or "Approval".
  // T3 exposes a row's status only as a word in its aria-label ("Title, Done, project"), so
  // swap that word. A re-render undoes it, so shoot right away.
  const fakeState = (state, role = shownRole ?? "edit") =>
    page.evaluate(
      ({ state, title, words }) => {
        const rows = [...document.querySelectorAll("[data-sidebar-row][aria-label]")].filter((el) => el.closest("[data-thread-item]"));
        const row = rows.find((el) => el.getAttribute("aria-label").startsWith(`${title},`)) ?? rows[0];
        if (!row) throw new Error("No sidebar thread row to fake a state on");
        const label = row.getAttribute("aria-label");
        // "Title, Word, project" or, for a thread at rest, "Title, project".
        const head = title && label.startsWith(`${title},`) ? title : label.split(",")[0];
        const rest = label.slice(head.length).replace(new RegExp(`^, (${words})(?=,|$)`), "");
        row.setAttribute("aria-label", `${head}, ${state}${rest}`);
        return row.getAttribute("aria-label");
      },
      { state, title: th[role]?.title ?? "", words: STATE_WORDS },
    );

  // Save a screenshot only after the page is scrubbed and checked for private values.
  const shot = async (file, { jpg = true } = {}) => {
    const text = await page.evaluate(pageTextInPage);
    const found = leaks.filter((re) => re.test(text));
    if (found.length) {
      // Say where, with the value itself masked.
      const where = found.map((re) => {
        const m = re.exec(text);
        const i = m?.index ?? 0;
        return `"${text.slice(Math.max(0, i - 40), i).replace(/\s+/g, " ")}[…]${text.slice(i + (m?.[0].length ?? 0), i + (m?.[0].length ?? 0) + 40).replace(/\s+/g, " ")}"`;
      });
      throw new Error(`A private value is still on the page; screenshot not saved. Near: ${where.join("; ")}`);
    }
    fs.mkdirSync(path.dirname(file), { recursive: true });
    await page.screenshot({ path: file });
    return jpg ? [file, smallJpg(file)] : [file];
  };

  return { browser, context, page, views, openThread, fakeState, shot, threadUrl, threads: th, settle, setPanel, closeOverlays };
}

// The terminal draws on a canvas, so its text can't be checked. Instead make sure the shell
// loaded the demo rc file (neutral prompt, no user dotfiles) before the shot.
export async function waitForDemoShell(L) {
  const marker = path.join(L.support, "shell", "loaded");
  for (let i = 0; i < 60 && !fs.existsSync(marker); i++) await new Promise((r) => setTimeout(r, 200));
  if (!fs.existsSync(marker)) throw new Error("The terminal didn't load the demo shell config, so it might show a real prompt. Not saving.");
}
