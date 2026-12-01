// Counts and the first box for a fixed list of selectors: the hooks src/css/*.css relies on (see
// docs/hooks.md), plus class hooks the data-* survey cannot see. A count of 0 in the view where the
// part is on screen means the hook is gone in this T3 version.
// Run: node tools/demo.mjs eval <theme.json> tools/probes/selectors.js <view> --instance <name>
const LIST = [
  "[data-app-sidebar]", '[data-slot="sidebar-inner"]', "[data-sidebar-control]", "[data-thread-item]", "[data-sidebar-row]", '[data-sidebar-row][aria-current="page"]',
  '[data-testid="sidebar-row-card"]', '[data-testid="sidebar-row-folder"]', '[data-testid="sidebar-row-slim"]', '[data-testid="sidebar-draft-row"]', 'li[data-testid$="-header"]',
  '[data-sidebar="menu-button"]', '[data-slot="sidebar-footer"] li:not(:has(>[data-sidebar]))', '[data-slot="project-monogram"]', "[data-environment-identification]",
  "[data-chat-header]", 'nav[aria-label="Thread breadcrumb"] li', "[data-thread-title-chevron]", "[data-draft-project-trigger]", '[data-inline="true"]',
  '[data-workspace-area="conversation"]', ".messages-timeline-scroll", ".messages-timeline-row-frame", "[data-timeline-row-kind]", '[data-timeline-row-kind="work-toggle"]',
  '[data-message-role="user"]', '[data-message-role="assistant"]', "[data-user-message-bubble]", "[data-user-message-attribution]", "[data-thread-queue]", "[data-scroll-to-end]",
  ".chat-markdown", ".chat-markdown-codeblock", ".chat-markdown-codeblock-header", "code[data-inline-code]", "[data-language]", "[data-assistant-citation-chip]", "[data-minimap-strip]",
  "[data-v2-item-type]", '[data-v2-item-type="approval_request"]', '[data-slot="inline-button"]', '[data-slot="alert"][data-variant="error"]', "[data-timeline-loading]",
  ".chat-composer-lane", "[data-chat-composer-stack]", "[data-chat-composer-overlay]", '[data-slot="composer-shell"]', "[data-chat-composer-main-surface]", "[data-chat-composer-surface]",
  "[data-chat-composer-body]", '[data-testid="composer-editor"]', "[data-chat-composer-footer]", '[data-chat-composer-actions="right"]', '[data-chat-composer-controls="footer"]',
  "[data-composer-control-label]", "[data-chat-provider-model-picker-icon]", 'button[aria-label="Attach files"]', 'button[type="submit"]', 'button[aria-label="Stop generation"]',
  'button[aria-label="More composer controls"]', '[aria-label^="Context: "]', '[data-slot="composer-banner"]', '[data-slot="composer-context-strip"]', "[data-composer-command-drawer]",
  "[data-thread-details-card]", "[data-composer-context-control]", "[data-composer-label]", "[data-workspace-titlebar-controls]", '[data-panel-layout-controls] [data-slot="toggle"]',
  "[data-right-panel-toggle]", '[data-workspace-area="panel"]', "[data-right-panel-tabbar]", '[data-right-panel-tab-list] [data-active-tab="true"]', "[data-surface-subheader]",
  "[data-open-favorite-editor]", "[data-thread-terminal-drawer]", "[data-thread-terminal-drawer] canvas",
  '[data-slot="menu-popup"]', '[data-slot="menu-item"]', "[data-context-menu]", '[data-slot="popover-popup"]', "[data-chat-composer-floating-layer]", "[data-model-picker-content]",
  "[data-effort-row]", "[data-composer-permissions-trigger]", '[data-slot="select-popup"]', '[data-slot="select-item"]', '[data-slot="command-dialog-popup"]', '[data-slot="command-item"]',
  '[data-slot="dialog-popup"]', '[data-slot="alert-dialog-popup"]', '[data-slot="tooltip-popup"]', '[data-slot="toast-viewport"]', "[data-app-modal]",
  '[data-workspace-area="settings-nav"]', '[data-slot="settings-group"]', '[data-slot="switch"]', '[data-slot="checkbox"]', '[data-slot="select-trigger"]', "[data-theme-library-card]",
  '[data-slot="scroll-area-viewport"]', "svg.lucide",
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
