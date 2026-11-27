// The theme CSS as T3 installed it (after its filter): every adopted stylesheet's rules.
// Compare with your source to see what was dropped. The harness prints the same diff as
// warnings on every command; this probe shows the surviving text.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/installed-css.js new --instance <name>
return document.adoptedStyleSheets.map((sheet, i) => ({
  sheet: i,
  rules: sheet.cssRules.length,
  characters: [...sheet.cssRules].reduce((n, r) => n + r.cssText.length, 0),
  text: [...sheet.cssRules].map((r) => (r.cssText.length > 400 ? `${r.cssText.slice(0, 400)}… (${r.cssText.length} chars)` : r.cssText)),
}));
