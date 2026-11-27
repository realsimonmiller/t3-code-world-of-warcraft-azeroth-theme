// Counts and the first box for a fixed list of selectors: the hooks T3's theme guide and
// reference.md name, plus class hooks the data-* survey cannot see. A count of 0 in the view
// where the part is on screen means the hook is gone in this T3 version.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/selectors.js <view> --instance <name>
const LIST = [
  '[data-slot="sidebar"]', '[data-slot="sidebar-inner"]', "[data-thread-item]", "[data-sidebar-row]", '[data-sidebar-row][aria-current="page"]',
  '[data-slot="project-monogram"]', "[data-chat-header]", 'nav[aria-label="Thread breadcrumb"]', 'nav[aria-label="Thread breadcrumb"] li', 'li[aria-current="page"] h2',
  '[data-workspace-area="conversation"]', ".messages-timeline-scroll", "[data-timeline-row-kind]", '[data-message-role="user"]', '[data-message-role="assistant"]',
  "[data-user-message-bubble]", "[data-user-message-body]", "[data-user-message-attribution]", "[data-thread-find-text]", ".chat-markdown", ".chat-markdown-codeblock",
  ".chat-markdown h2", ".chat-markdown h3", ".chat-markdown ul", ".chat-markdown ol", ".chat-markdown table", ".chat-markdown th", ".chat-markdown td", ".chat-markdown blockquote",
  ".chat-markdown a", ".chat-markdown strong", ".chat-markdown em", ".chat-markdown pre", "code[data-inline-code]", "[data-language]", "[data-changed-files-state]",
  "[data-changed-files-header]", "[data-changed-file-row]", "[data-chat-composer-form]", '[data-slot="composer-host"]', ".composer-tiptap", '[data-testid="composer-editor"]',
  "[data-placeholder]", 'button[type="submit"]', 'button[aria-label="Submit message"]', 'button[aria-label="Stop generation"]', "[data-thread-details-card]",
  "[data-thread-terminal-drawer]", ".xterm", "[data-thread-terminal-drawer] canvas", "[data-settings-page-scroll]", '[data-slot="button"]', '[data-slot="input"]',
  '[data-slot="switch"]', '[data-slot="select-trigger"]', '[data-slot="dialog-popup"]', '[data-slot="alert-dialog-popup"]', '[data-slot="command-dialog-popup"]',
  '[data-slot="popover-popup"]', '[data-slot="menu-popup"]', '[data-slot="menu-item"]', '[data-slot="select-popup"]', '[data-slot="select-item"]', "[data-context-menu]",
  '[role="menu"]', '[role="menuitem"]', '[data-slot="tooltip-popup"]', '[data-slot="scroll-area-viewport"]', '[data-slot="scroll-area-scrollbar"]', '[data-slot="scroll-area-thumb"]',
  "svg.lucide", "[cmdk-item]", '[data-slot="command-item"]', '[data-slot="command-item"][data-highlighted]', "[data-right-panel-tabbar]", "[data-right-panel-tab-list] [data-active-tab=\"true\"]",
  "[data-right-panel-surface-content]", "[data-browser-surface-slot]", '[data-workspace-area="panel"]>[role="separator"]', "[data-panel-layout-controls] [data-slot=\"toggle\"][data-pressed]",
  '[data-testid="timeline-minimap"]', '[data-v2-item-type="approval_request"]', '[data-slot="composer-banner"]', '[data-slot="alert"]', "[data-app-modal]",
];
const out = [];
for (const sel of LIST) {
  let els;
  try { els = [...document.querySelectorAll(sel)]; } catch { out.push(`${sel}  INVALID`); continue; }
  const el = els.find((e) => e.getBoundingClientRect().width > 0) ?? els[0];
  const r = el?.getBoundingClientRect();
  out.push(`${sel}  x${els.length}${el ? `  ${el.tagName.toLowerCase()} ${Math.round(r.x)},${Math.round(r.y)} ${Math.round(r.width)}x${Math.round(r.height)}` : ""}`);
}
return out.join("\n");
