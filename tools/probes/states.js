// Each sidebar row's aria-labels, to see the status words theme selectors can match.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/states.js <view> --instance <name>
return [...document.querySelectorAll("[data-thread-item]")]
  .map((row) => {
    const main = row.querySelector("[data-sidebar-row]");
    const others = [...row.querySelectorAll("[aria-label]")].filter((el) => el !== main).map((el) => el.getAttribute("aria-label"));
    return `${main?.getAttribute("data-testid") ?? "?"}  "${main?.getAttribute("aria-label") ?? ""}"${main?.getAttribute("aria-current") ? "  [aria-current]" : ""}  | ${[...new Set(others)].join(" | ")}`;
  })
  .join("\n");
