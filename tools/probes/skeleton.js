// The element tree under a few key hooks: tag, data-* attributes, role, aria-label and box,
// without Tailwind classes. Edit ROOTS to look at something else.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/skeleton.js <view> --instance <name>
const ROOTS = [
  ["[data-thread-item]:has([aria-current])", 5],
  ["[data-chat-header]", 4],
  ['[data-timeline-row-kind="message"]:has([data-user-message-body])', 6],
  ['[data-timeline-row-kind="message"]:has([data-message-role="assistant"])', 4],
  ['[data-v2-item-type="approval_request"]', 4],
  ["[data-thread-queue]", 4],
  ["[data-chat-composer-form]", 6],
  ["[data-thread-details-card]", 3],
  ['[data-slot="sidebar-footer"]', 3],
];
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi;
const line = (el, depth) => {
  const r = el.getBoundingClientRect();
  const attrs = [...el.attributes]
    .filter((a) => a.name.startsWith("data-") || ["role", "aria-label", "aria-current", "aria-pressed", "type"].includes(a.name))
    .map((a) => `[${a.name}${a.value ? `="${a.value.replace(UUID, "<id>").slice(0, 48)}"` : ""}]`)
    .join("");
  const cls = typeof el.className === "string" ? el.className.split(/\s+/).filter((c) => /^(chat-|messages-|composer-|lucide$|xterm)/.test(c)).map((c) => `.${c}`).join("") : el.classList?.contains("lucide") ? ".lucide" : "";
  const cs = getComputedStyle(el);
  const flags = [cs.position !== "static" ? cs.position : "", cs.overflow !== "visible" ? `overflow:${cs.overflow}` : "", cs.contain !== "none" ? `contain:${cs.contain}` : "", cs.contentVisibility !== "visible" ? `cv:${cs.contentVisibility}` : ""].filter(Boolean).join(" ");
  const text = el.children.length === 0 && el.textContent.trim() ? ` "${el.textContent.trim().slice(0, 28)}"` : "";
  return `${"  ".repeat(depth)}${el.tagName.toLowerCase()}${cls}${attrs} ${Math.round(r.width)}x${Math.round(r.height)}${flags ? ` {${flags}}` : ""}${text}`;
};
const out = [];
const walk = (el, depth, max) => {
  out.push(line(el, depth));
  if (depth >= max) return;
  const kids = [...el.children].filter((c) => c.tagName !== "svg" || depth < max);
  for (const c of kids.slice(0, 8)) c.tagName.toLowerCase() === "svg" ? out.push(line(c, depth + 1)) : walk(c, depth + 1, max);
  if (kids.length > 8) out.push(`${"  ".repeat(depth + 1)}… ${kids.length - 8} more`);
};
for (const [sel, max] of ROOTS) {
  const el = document.querySelector(sel);
  out.push(`## ${sel}${el ? "" : "  (not on this view)"}`);
  if (el) walk(el, 0, max);
}
return out.join("\n");
