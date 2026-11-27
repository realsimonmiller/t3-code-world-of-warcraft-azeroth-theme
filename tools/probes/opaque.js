// Large layers (at least 200x200) that paint something: a background colour that is not
// transparent, a background image, or a backdrop filter. These sit between the wallpaper on
// <html>/<body> and the eye. Alpha below 1 is shown, so translucent layers are easy to spot.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/opaque.js <view> --instance <name>
const out = [];
for (const el of [document.documentElement, ...document.querySelectorAll("body, body *")]) {
  const r = el.getBoundingClientRect();
  if (r.width < 200 || r.height < 200) continue;
  const cs = getComputedStyle(el);
  const bg = cs.backgroundColor;
  const transparent = bg === "rgba(0, 0, 0, 0)" || bg === "transparent";
  const blur = cs.backdropFilter && cs.backdropFilter !== "none";
  if (transparent && cs.backgroundImage === "none" && !blur) continue;
  const first = ["data-slot", "data-testid", "data-workspace-area", "role", "id"];
  const attrs = [...el.attributes]
    .filter((a) => (a.name.startsWith("data-") && a.value.length < 40) || a.name === "id" || a.name === "role")
    .sort((a, b) => (first.indexOf(a.name) + 1 || 9) - (first.indexOf(b.name) + 1 || 9))
    .map((a) => `[${a.name}${a.value ? `="${a.value}"` : ""}]`)
    .slice(0, 4);
  let depth = 0;
  for (let p = el; p.parentElement; p = p.parentElement) depth++;
  out.push(`${String(depth).padStart(2)} ${el.tagName.toLowerCase()}${attrs.join("")} ${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)} bg:${transparent ? "-" : bg}${cs.backgroundImage !== "none" ? " +image" : ""}${blur ? ` backdrop:${cs.backdropFilter}` : ""}${cs.position === "fixed" ? " fixed" : ""}`);
}
return out.join("\n");
