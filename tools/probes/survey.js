// Every data-* hook on the page with counts and the first element's tag and box, then the
// aria-label patterns. Attributes whose value is a small fixed vocabulary are listed per value.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/survey.js <view> --instance <name>
const BY_VALUE = new Set([
  "data-slot", "data-testid", "data-timeline-row-kind", "data-workspace-area", "data-message-role", "data-v2-item-type",
  "data-sidebar", "data-side", "data-variant", "data-size", "data-orientation", "data-state", "data-changed-files-state",
  "data-active-tab", "data-right-panel-surface-kind", "data-kind", "data-status", "data-panel-layout-controls", "data-tone",
]);
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi;
const box = (el) => {
  const r = el.getBoundingClientRect();
  return `${el.tagName.toLowerCase()} ${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}`;
};
const hooks = {};
const aria = {};
for (const el of document.querySelectorAll("*")) {
  for (const a of el.attributes) {
    if (a.name.startsWith("data-")) {
      const key = BY_VALUE.has(a.name) && a.value.length < 60 ? `[${a.name}="${a.value.replace(UUID, "<id>")}"]` : `[${a.name}]`;
      (hooks[key] ??= { n: 0, first: box(el) }).n++;
    } else if (a.name === "aria-label") {
      const key = `${el.tagName.toLowerCase()}${el.getAttribute("role") ? `[role=${el.getAttribute("role")}]` : ""} "${a.value.replace(UUID, "<id>").slice(0, 70)}"`;
      (aria[key] ??= { n: 0, first: box(el) }).n++;
    }
  }
}
const fmt = (o) => Object.entries(o).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => `${k}  x${v.n}  ${v.first}`);
return ["# hooks", ...fmt(hooks), "", "# aria-label", ...fmt(aria)].join("\n");
