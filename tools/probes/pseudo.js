// Elements that already draw a ::before or ::after (content is not none), grouped by their
// best hook. A theme that wants the pseudo-element there must reset content, position,
// opacity and the like, and loses whatever the app drew with it.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/pseudo.js <view> --instance <name>
const name = (el) => {
  const pick = ["data-slot", "data-testid", "data-timeline-row-kind", "data-workspace-area", "data-message-role"];
  for (const a of pick) if (el.hasAttribute(a)) return `[${a}="${el.getAttribute(a)}"]`;
  const data = [...el.attributes].find((a) => a.name.startsWith("data-") && !/^data-(state|side|orientation|open|closed|disabled|pressed|highlighted)$/.test(a.name));
  if (data) return `[${data.name}]`;
  if (el.getAttribute("role")) return `${el.tagName.toLowerCase()}[role=${el.getAttribute("role")}]`;
  const up = el.closest("[data-slot],[data-testid],[data-workspace-area]");
  const upName = up ? (up.dataset.slot ? `[data-slot="${up.dataset.slot}"]` : up.dataset.testid ? `[data-testid="${up.dataset.testid}"]` : `[data-workspace-area="${up.dataset.workspaceArea}"]`) : "";
  return `${upName} ${el.tagName.toLowerCase()}${typeof el.className === "string" && el.className.includes("chat-markdown") ? ".chat-markdown…" : ""}`.trim();
};
const out = {};
for (const el of document.querySelectorAll("body *")) {
  const r = el.getBoundingClientRect();
  if (!r.width && !r.height) continue;
  for (const p of ["::before", "::after"]) {
    const cs = getComputedStyle(el, p);
    if (cs.content === "none" || cs.content === "normal") continue;
    const key = `${name(el)}${p}`;
    const o = (out[key] ??= { n: 0, sample: "" });
    o.n++;
    if (!o.sample) o.sample = `content:${cs.content.slice(0, 20)} position:${cs.position} ${cs.width}x${cs.height} bg:${cs.backgroundColor}${cs.backgroundImage !== "none" ? "+image" : ""}`;
  }
}
return Object.entries(out).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}  x${v.n}  ${v.sample}`).join("\n");
