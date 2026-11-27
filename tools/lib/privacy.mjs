// Values that must never appear in a screenshot, and the in-page scrubber.
//
// Replaced: this machine's hostname (and any "agentbox-…" name), the home folder, the user
// name where it reads as a user name (paths, user@host), the git author's name and address.
// The bare word "agent" is everywhere in T3's own interface text, so it is only replaced in
// path or login positions.

import { execFileSync } from "node:child_process";
import os from "node:os";
import { DEMO_USER, MACHINE_NAME } from "./instance.mjs";

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function gitGlobal(key) {
  try {
    return execFileSync("git", ["config", "--global", "--get", key], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return "";
  }
}

export function privateRules() {
  const user = os.userInfo().username;
  const home = os.homedir();
  const host = os.hostname();
  const name = gitGlobal("user.name");
  const email = gitGlobal("user.email");
  const rules = []; // [source, flags, replacement]
  const add = (re, rep, flags = "g") => rules.push([re, flags, rep]);
  if (home && home !== "/") add(esc(home), `/home/${DEMO_USER}`);
  if (host) {
    add(esc(host), MACHINE_NAME, "gi");
    add(esc(host.split(".")[0]), MACHINE_NAME, "gi");
  }
  add("agentbox-[A-Za-z0-9._-]+", MACHINE_NAME, "gi");
  if (email) add(esc(email), "adventurer@example.invalid", "gi");
  if (name) {
    add(esc(name), "Demo Adventurer", "gi");
    for (const part of name.split(/\s+/).filter((p) => p.length >= 3)) add(`\\b${esc(part)}\\b`, "Adventurer", "gi");
  }
  if (user && user.length >= 3) {
    add(`(^|[\\s/~"'(])${esc(user)}(?=@)`, `$1${DEMO_USER}`);
    add(`/${esc(user)}(?=/|\\b)`, `/${DEMO_USER}`);
    add(`~${esc(user)}\\b`, `~${DEMO_USER}`);
  }
  return rules;
}

// Patterns that make a screenshot unsafe if still present after scrubbing.
export function leakPatterns() {
  const user = os.userInfo().username;
  const out = [os.homedir(), os.hostname(), os.hostname().split(".")[0], gitGlobal("user.name"), gitGlobal("user.email")]
    .filter((v) => v && v.length >= 3)
    .map((v) => [esc(v), "i"]);
  out.push(["agentbox-", "i"]);
  if (user) out.push([`(^|[\\s/~])${esc(user)}@|/${esc(user)}(/|\\b)|~${esc(user)}\\b`, ""]);
  return out;
}

// Runs in the page (addInitScript): fix text nodes and attributes now and on every change.
export function scrubInPage(rules) {
  const res = rules.map(([s, f, r]) => [new RegExp(s, f), r]);
  const fix = (s) => res.reduce((acc, [re, r]) => acc.replace(re, r), s);
  const ATTRS = ["title", "aria-label", "placeholder", "alt", "data-tooltip", "value"];
  const fixEl = (el) => {
    for (const a of ATTRS) {
      const v = el.getAttribute?.(a);
      if (v) {
        const n = fix(v);
        if (n !== v) el.setAttribute(a, n);
      }
    }
  };
  const visit = (root) => {
    if (!root) return;
    if (root.nodeType === 3) {
      const n = fix(root.nodeValue);
      if (n !== root.nodeValue) root.nodeValue = n;
      return;
    }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) fixEl(root);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      const n = fix(t.nodeValue);
      if (n !== t.nodeValue) t.nodeValue = n;
    }
    if (root.querySelectorAll) for (const el of root.querySelectorAll(ATTRS.map((a) => `[${a}]`).join(","))) fixEl(el);
  };
  const fixTitle = () => {
    const n = fix(document.title);
    if (n !== document.title) document.title = n;
  };
  window.__t3scrub = () => (visit(document.documentElement), fixTitle());
  const start = () => {
    window.__t3scrub();
    new MutationObserver((ms) => {
      for (const m of ms) {
        if (m.type === "characterData") visit(m.target);
        else if (m.type === "attributes") fixEl(m.target);
        else for (const n of m.addedNodes) visit(n);
      }
      fixTitle();
    }).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  };
  if (document.documentElement) start();
  else document.addEventListener("DOMContentLoaded", start);
}

// Runs in the page: everything visible as text or in the checked attributes.
export function pageTextInPage() {
  window.__t3scrub?.();
  const ATTRS = ["title", "aria-label", "placeholder", "alt", "data-tooltip", "value"];
  const attrs = [...document.querySelectorAll(ATTRS.map((a) => `[${a}]`).join(","))].flatMap((el) => ATTRS.map((a) => el.getAttribute(a) ?? ""));
  // Only inputs that can show their value (T3 keeps hidden, aria-hidden inputs with paths).
  const inputs = [...document.querySelectorAll("input,textarea")]
    .filter((el) => el.type !== "hidden" && el.offsetParent !== null && el.getAttribute("aria-hidden") !== "true")
    .map((el) => el.value ?? "");
  const texts = [];
  const walker = document.createTreeWalker(document.body ?? document.documentElement, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode())
    if (!t.parentElement?.closest("script,style,noscript,template")) texts.push(t.nodeValue);
  return [document.title, document.body?.innerText ?? "", texts.join(" "), ...attrs, ...inputs].join("\n");
}
