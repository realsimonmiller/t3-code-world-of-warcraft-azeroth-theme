# DOM hooks in T3 Code 0.1.11

Surveyed in the demo app (web client, 1600×1000) with `tools/probes/`. Counts are `xN` in the
named view; boxes are `x,y w×h`. Raw output per view is in
`/home/agent/work/t3-wow-demo/survey/` (`<view>.survey|selectors|pseudo|opaque|states.txt`);
rerun `tools/probes/survey-all.mjs` after a T3 update. Tailwind classes are left out on
purpose; only the class hooks listed here are stable-looking.

## Layout

| Hook | Box | Notes |
| --- | --- | --- |
| `html[data-theme-id="<id>"][data-theme-selected][data-chat-width]` | 0,0 1600×1000 | theme id is on `<html>` |
| `[data-slot="sidebar-wrapper"]` | 0,0 1600×1000 | also `[data-panel-animations]`, `[data-sidebar-state]` |
| `[data-slot="sidebar"]`, `[data-slot="sidebar-container"]`, `[data-workspace-area="sidebar"]`, `[data-app-sidebar]` | 0,0 256×1000 | `[data-state="expanded"]`, `[data-side="left"]`, `[data-variant="sidebar"]` |
| `[data-slot="sidebar-inner"]` | 0,0 255×1000 | paints the sidebar (colour and a gradient image) |
| `[data-slot="sidebar-rail"]` | 247,0 16×1000 | resize handle, `aria-label="Resize Sidebar"` |
| `main[data-slot="sidebar-inset"]` | 256,0 1344×1000 | everything right of the sidebar |
| `[data-chat-column]` > `[data-chat-canvas]` | 256,0 1344×1000 / 256,52 1344×948 | |
| `header[data-chat-header]` | 256,0 1344×52 | |
| `[data-workspace-area="conversation"]` | 256,52 1344×948 | `role="region"`, `aria-label="Conversation"` |
| `[data-workspace-area="composer"]`, `[data-chat-composer-overlay]` | 256,678 1344×322 | bottom band the composer floats in |
| `[data-workspace-area="details"]` | holds the details card | |
| `[data-workspace-area="terminal"]` = `aside[data-thread-terminal-drawer]` | 256,720 804×280 | only while open |
| `[data-workspace-area="panel"]` | 1060,0 540×1000 | right panel, only while open |
| `[data-workspace-area="settings"]`, `"settings-nav"` | inside the settings modal | |

## Sidebar

- Header group `[data-slot="sidebar-group"]` 0,52 255×48: search `input[aria-label="Search threads"]`
  in `[data-slot="input-control"]`, then buttons `Filter threads by project`, `Add project`,
  `New thread`. Top left: `a[aria-label="T3 Code home"]`, `button[aria-label="Toggle main sidebar"]`.
- List `[data-slot="sidebar-content"]` 0,100 255×856 (also `[data-slot="scroll-area-viewport"]`).
- Footer `[data-slot="sidebar-footer"]` 0,956 255×44: `ul[data-slot="sidebar-menu"]` of
  `li[data-slot="sidebar-menu-item"]` 32×32, buttons `Settings`, `Pull requests`, `Issues`, `Usage`.
- `[data-slot="project-monogram"]` 16×16, one per row and one in the breadcrumb.

Rows:

| Variant | Hook | Size |
| --- | --- | --- |
| Card (default) | `li[data-thread-item]` > `div[role="button"][data-sidebar-row][data-testid="sidebar-row-card"]` | li 239×82, row 239×78 |
| Folder (Labs "Boring sidebar") | `[data-testid="sidebar-row-folder"][data-sidebar-parent]` under `li[data-testid="sidebar-project-folder"]` 239×32 | 239×36 |
| Folder, two lines (Labs "Two-line folder rows") | same hooks | 239×54 |
| In the Working shelf | row has `[data-sidebar-parent="shelf:working"]`; header `li[data-testid="sidebar-working-header"]`, `button[data-testid="sidebar-working-shelf-toggle"]` | header 235×32 |
| Settled shelf | `li[data-testid="sidebar-settled-header"]`, `button[data-testid="sidebar-settled-shelf-toggle"][data-sidebar-row="shelf:settled"]` | 235×32 at the bottom |
| Empty markers | `li[data-testid="sidebar-pinned-header"]`, `"sidebar-pinned-divider"`, `"sidebar-active-placeholder"`, `"sidebar-settled-placeholder"` | 0 high when unused |

- Selected row: `[data-sidebar-row][aria-current="page"]`.
- `li[data-thread-item]` has `content-visibility:auto`. Inside a card: three plain `div` lines
  (project and status, title, branch and agent icon) with no hooks; the status pill is an
  unhooked `span`.
- Row actions `button[aria-label="Snooze thread"]`, `"Settle thread"` appear on hover.
- A thread that starts working moves out of the list into the Working shelf at the bottom and
  stays there for at least 4 s after it finishes.

### Thread state

The only hook is a word in the row's `aria-label`: `Title, Word, project`. A thread you have
opened and that is at rest has no word: `Title, project`.

| Seen for real | Selector |
| --- | --- |
| `Working` (during a turn) | `[data-thread-item]:has([aria-label*=", Working"])` |
| `Approval` (pending file-change approval) | `…", Approval"` |
| `Input` (pending question; stays after the request is cancelled) | `…", Input"` |
| `Failed` | `…", Failed"` |
| `Done` (finished, not opened since) | `…", Done"` |

`Connecting`, `Waiting`, `Request`, `Limited`, `Completed`, `Woke` are from reference.md and
were not produced here. In the open thread, working shows as
`[data-timeline-row-kind="working"]` (x1, 736×43, the "Working for 12s" line) plus live rows,
and the composer's submit button becomes `button[aria-label="Stop generation"]`.

### The update button in the footer

When T3 has an update to offer, the footer's `ul` gets a fifth `li` (classes `ml-auto shrink-0`)
that holds no `[data-sidebar=menu-button]`: a plain round `button[aria-label="Update 1 provider"]`
of 32 px. While an update runs the `li` is a container (`@container/sidebar-update`) around a
`div` with an invisible full-size `button`, a label and an action link that only show when the
`li` is 5rem wide or more, and a `span` with the icon or a countdown ("5s"). Select the `li` with
`li:not(:has(>[data-sidebar]))` and style its only child. Its dialog ("Update 1 machine?") is an
`alert-dialog-popup` with a table between `alert-dialog-header` and `alert-dialog-footer`.
Read from the 0.1.13 client code and Simon's screenshots; in the harness it is a stand-in
element (no update is on offer there).

### Nightly (0.1.14-nightly.20261127) differences seen so far

- Beside the wordmark: `span[data-slot=badge][data-environment-identification=pill]` with the
  text "Nightly" (or "Dev"), in a `div.h-7` inside the header's `div.h-8.overflow-hidden`, which
  wraps and so hides what does not fit. Nothing tells the two labels apart.
- The model menu (`[data-slot=popover-popup][data-chat-composer-floating-layer]`) ends in a row
  `div:has(>[data-composer-permissions-trigger])`: `div[role=radiogroup][aria-label="Fast Mode"]`
  with two `button[role=radio][aria-checked]` (Standard, Fast; only for models that have it), a
  `div` round `button[aria-pressed]` (Ultracode), and the access menu
  `button[data-composer-permissions-trigger][data-slot=menu-trigger]`.
- The new-thread screen centres the composer with `[data-chat-composer-overlay]` as a column and
  a `::before` spacer of `max(0px, 50% - 80px)`; 0.1.13 used a row with `items-center`.
- Messages written while the agent works wait in `section[data-thread-queue]` at the end of the
  timeline (Settings, Chat, Follow-up behavior "Queue"; with "Steer", the default, Ctrl+Enter
  queues one message): `ol > li[aria-label^="Queued message"]`, each a box
  `div.border.border-dashed` (no fill of its own, grey text) and under it a row with "Send now",
  `button[aria-label="Edit queued message"]` and `button[aria-label="Remove queued message"]`.
  `li[aria-current=true]` while it is being edited in the composer.

## Header

`header[data-chat-header]` > `nav[aria-label="Thread breadcrumb"]` > `ol` > `li` (project, with
monogram), `li` (the slash), `li[aria-current="page"]` > `h2` (title). Text spans:
`[data-slot="workspace-breadcrumb-text"]` x3. The title is a button
`[aria-label="Thread actions for <title>"]` with `[data-thread-title-chevron]`; on the
new-thread screen there is `button[data-draft-project-trigger]` in the page instead.

Right side: `[data-workspace-titlebar-controls]` (position fixed, 92×52) >
`[data-panel-layout-controls="true"]` with three `[data-slot="toggle"]` buttons 28×28:
`Toggle thread details panel` (wrapped in `[data-thread-panel-toggle]`),
`Toggle terminal drawer`, `Toggle right panel` (`[data-right-panel-toggle]`). State:
`aria-pressed="true"` and `[data-pressed]`. `button[aria-label="Maximize panel"]` sits beside
them.

## Conversation

- Scroller: `.messages-timeline-scroll` (256,52 1344×948, `overflow-y:auto`, native scrollbar;
  the same element carries `[data-workspace-focus-default]`).
  Content column is 736 wide at x 540 (728 for message bodies).
- Rows: `div[data-timeline-row-kind][data-timeline-row-id]`, direct hook for everything.
  The row itself has no `contain`, no `overflow` and static position.

| `data-timeline-row-kind` | What |
| --- | --- |
| `message` | a user or assistant message; the same element carries `[data-message-role="user"\|"assistant"]` and `[data-message-id]` |
| `turn-fold` | the "Worked for 15s" line, 736×42, a button that unfolds the work log |
| `work` | one finished work-log entry; inner `[data-v2-item-type]` |
| `working` | "Working for 12s", only during a turn |
| `work-live` | the live work entry during a turn (seen with a pending request) |
| `thinking` | "Thinking" row during a turn (new; not in reference.md) |

- `[data-v2-item-type]` values seen: `reasoning`, `command_execution`, `error`,
  `system_notice`, `approval_request`. Each has `[data-v2-item-visibility]`, `[data-work-entry-id]`.
- User message: `[data-message-role="user"]` > `div` > `div[data-user-message-bubble]`
  (position relative; hidden `h3` "You") … `div[data-user-message-body][data-thread-find-text]`.
  Below the bubble: time `p` and buttons `Edit from here`, `Copy message`, `Copy prompt link`.
- A message sent by the CLI or another agent is not a bubble: it is a collapsed pill
  "Agent …" with `[data-user-message-attribution]` (still inside `[data-user-message-bubble]`).
- Assistant message: `[data-message-role="assistant"]` holds `.chat-markdown[data-thread-find-text]`
  with plain `h2`, `h3`, `ul`, `ol`, `table`/`th`/`td`, `blockquote`, `a`, `strong`, `em`,
  `code[data-inline-code]`. File mentions are links with `[data-pierre-icon]` icons. Under it:
  `Copy message`, `Fork from this response`, `Reply to this response`.
- Code block: `.chat-markdown-codeblock[data-language]` (728 wide) > header with
  `span[aria-label="Language: typescript"]` and `span[role="toolbar"][aria-label="Code block actions"]`
  (`Disable line wrap`, `Copy code`), then `pre`.
- Changed files: `[data-changed-files-state="tree"]` 728×84 > `[data-changed-files-header]`
  (sticky, 40 high: "1 changed file", `span[role="group"][aria-label="10 additions, 3 deletions"]`,
  `Expand all folders`, `Open diff`) and rows `[data-changed-file-row="<path>"]` 712×28.
- Approval request: **inline in the timeline, not a dialog.**
  `div[data-v2-item-type="approval_request"][role="group"][aria-label="File change approval"]`
  736×48 with `code[data-approval-detail]` and `[data-slot="inline-button"]` x2 (Decline,
  Approve) plus `[data-slot="menu-trigger"][aria-label="More approval options"]`. The composer
  placeholder turns into "Send feedback to decline this request" and its permission control
  reads "Supervised".
- Question from the agent: a banner on top of the composer, `[data-slot="composer-banner"][data-variant="info"]`
  562,686 692×196 inside `[data-chat-composer-top-drawer]`, with
  `button[data-pending-user-input-toggle]`, `[data-pending-user-input-dismiss]`,
  `[data-slot="collapsible-panel"]` holding the options, and a `Submit` button.
- Failure: `[data-slot="alert"][data-variant="error"]` 427×50 at the top of the canvas (with
  `alert-description`, `alert-action`) and a `[data-v2-item-type="error"]` row "Provider error".
- Minimap: `[data-testid="timeline-minimap"]` at the conversation's left edge, with
  `[data-minimap-strip]`, buttons `Previous turn`, `Next turn`.
- New-thread screen: `[data-timeline-loading="true"]` 256,52 1344×948 covers the canvas;
  `[data-context-row]`, `[data-slot="composer-context-strip"]` under the composer.

## Composer

`form[data-chat-composer-form]` = `[data-slot="composer-host"]` = `[data-slot="composer-shell"]`
(736×112 at rest, x 540) inside `[data-chat-composer-stack]`.

```
form[data-chat-composer-form]
  [data-slot="composer-banner-attachment"]        0×0 unless a banner is shown
  [data-chat-composer-main-surface]               736×112, relative
    [data-chat-composer-surface]                  734×110  (the visible box)
      [data-chat-composer-body]                   734×70
        .composer-tiptap[data-testid="composer-editor"][data-composer-rich-text][role="textbox"]
      [data-chat-composer-footer]                 734×40
        button[aria-label="Attach files"]
        [data-chat-composer-actions="right"]
          [data-chat-composer-controls="footer"]  model picker and context controls
          button[aria-label="Start voice input"]
          button[type="submit"][aria-label="Submit message"]   32×32
```

- Model picker: `button[data-chat-provider-model-picker]` (161×28,
  `aria-label="Claude Haiku 5.5, Medium"`) with `[data-chat-provider-model-picker-label]`.
- `[data-placeholder]` does not exist in 0.1.11.
- Controls carry `[data-composer-control-label]`, `[data-composer-control-icon]`,
  `[data-composer-shortcut]`; `button[aria-label="More composer controls"]`.

## Thread details card

`aside[aria-label="Thread details"]` > `div[data-thread-details-card]` 1308,64 280×231:
`overflow:hidden`, `contain:paint`, translucent (alpha 0.84) with `backdrop-filter:blur(16px)`.
Inside: a `[data-slot="scroll-area-viewport"]`, `section[aria-label="Workspace"]`,
`section[aria-label="Version Control"]`, `[data-thread-panel-run-context]`. It is hidden while
the right panel is open.

## Right panel

`[data-workspace-area="panel"][data-preview-panel-mode="inline"]` 1060,0 540×1000 >
`[role="separator"]` (4 wide, the resize handle), `[data-right-panel-tabbar]` 539×52 >
`[data-right-panel-tab-list]` with tabs `[data-active-tab="true"|"false"]` (92×24) and
`button[aria-label="Add panel surface"]`; then `[data-right-panel-surface-content]` 539×948,
`role="region"`, `aria-label="Workspace panel: <tab>"`.

- Empty panel: an "Open a surface" list (Browser, Terminal, Files, Diff, Pull request, Linked
  items, Device, Side chat).
- File surface: `[data-surface-subheader]` 539×28, `[data-file-breadcrumbs]` with
  `li[data-file-crumb]`, the code in a `diffs-container` custom element, and
  `aside[aria-label="File explorer"]` > `[data-file-browser-panel]` 255×908 >
  `file-tree-container[data-file-tree-virtualized]`. Code and tree internals are custom
  elements; style them with colour roles.
- The Browser surface was not surveyed.

## Terminal drawer

`aside[data-thread-terminal-drawer][data-workspace-area="terminal"][aria-label="Terminal"]`
256,720 804×280. The terminal is one `canvas` (there is no `.xterm` element), plus
`textarea[aria-label="Terminal input"]` and `div[role="scrollbar"][aria-label="Terminal scrollback"]`.
Buttons top right: split horizontally, split vertically, `New Terminal`, `Close Terminal`.

## Menus, popovers, dialogs, tooltips

| What | Popup hook | Items |
| --- | --- | --- |
| Button menus (Git action options, Snooze, Choose editor) | `[data-slot="menu-popup"][role="menu"]` | `[data-slot="menu-item"][role="menuitem"]` |
| Thread actions menu and row right-click | `div[data-context-menu][role="menu"]`, **no `data-slot`** | `button[role="menuitem"]`, no `data-slot`; `[data-context-menu-separator]`, `[data-context-menu-chevron]` |
| Model picker | `[data-slot="popover-popup"][role="dialog"]` 554×393 in `[data-slot="popover-positioner"]` | `[data-model-picker-sidebar]`, `[data-model-picker-content]` with `[data-slot="combobox-input"]`, `[data-slot="combobox-list"][role="listbox"]`, `[data-slot="combobox-item"]` (`[data-selected]`), `[data-model-picker-effort]` with `button[data-effort-row]` |
| Select (settings) | `[data-slot="select-popup"]` > `[data-slot="select-list"][role="listbox"]` | `[data-slot="select-item"][role="option"]` |
| Command palette (Ctrl+K), Add project | `[data-slot="command-dialog-popup"][data-command-palette][role="dialog"]` 512,100 576×420, with `command-dialog-backdrop` | `[data-slot="autocomplete-input"]`, `[data-slot="command-list"]`, `[data-slot="command-group-label"]`, `[data-slot="command-item"]` 558×32 (`[data-highlighted]`), `kbd[data-slot="command-shortcut"]`, `[data-slot="command-footer"]`. No `[cmdk-item]`. |
| Confirmation | `[data-slot="alert-dialog-popup"][role="alertdialog"]` 512×171, with `alert-dialog-backdrop`, `-header`, `-title`, `-description`, `-footer`, `-close` | |
| Dialog | `[data-slot="dialog-popup"][role="dialog"]` with `dialog-backdrop`, `dialog-header`, `dialog-title`, `dialog-panel` | |
| Tooltip | `[data-slot="tooltip-popup"]` in `tooltip-positioner[data-side]` | 27 high |
| Toasts | `[data-slot="toast-viewport"]` 1208,84 360 wide | |

- Popups (menu, context menu, popover) are translucent (alpha 0.84) with
  `backdrop-filter:blur(16px) saturate(1.08)`. Dialog backdrops are alpha 0.64 with `blur(4px)`.
- Open state: `[data-open]` on popup and backdrop; triggers get `[data-popup-open]`.
- Tooltip triggers: `[data-slot="tooltip-trigger"]` (about 75 on a thread view).

## Settings

Settings is a modal over the app, not a page: `div[data-app-modal]` =
`[data-slot="dialog-popup"]` 160,40 1280×920 on a `dialog-backdrop`. A dialog opened from it
(Add theme, 768×596) is a second `[data-slot="dialog-popup"]`; the outer one gets
`[data-nested-dialog-open]`.

- Nav: `nav[data-workspace-area="settings-nav"]` 240 wide, items `button[data-settings-section]`
  223×32 x21, search `input[aria-label="Search settings"]`.
- Page: `[data-workspace-area="settings"]` > `[data-settings-page-scroll]` 401,89 1038×870 >
  `[data-slot="settings-group"]` (848 wide, tinted alpha 0.4) > `[data-slot="settings-row"]` 846×66.
- Controls: `[data-slot="switch"]` 30×18 with `[data-slot="switch-thumb"]` 14×14
  (`[data-checked]` / `[data-unchecked]`), `[data-slot="select-trigger"]` 160×28 with
  `select-value` and `select-icon`, `[data-slot="input"]` in `[data-slot="input-control"]`,
  `[data-slot="button"]`, `[data-slot="collapsible-trigger"]`, `kbd[data-slot="kbd"]`.
- Appearance: theme cards `[data-theme-library-card]` 277×126 x8.

## Elements that already use a pseudo-element

A theme that takes one of these over replaces what the app drew.

| Host | Pseudo | App's use |
| --- | --- | --- |
| `[data-slot="composer-shell"]` | `::before` | the composer's translucent fill (alpha 0.8), 736×111 |
| `[data-slot="composer-host"]` | `::after` (and `::before` on the new-thread screen and with a banner) | overlay, transparent at rest |
| `[data-chat-composer-main-surface]` | `::after` | overlay |
| `[data-slot="composer-banner"]` | `::before`, `::after` | banner frame |
| `[data-slot="button"]`, `[data-slot="toggle"]`, icon buttons with `[data-slot="tooltip-trigger"]`, `[data-slot="menu-trigger"]`, `[data-slot="popover-trigger"]`, `[data-slot="select-trigger"]`, `[data-slot="alert-dialog-close"]` | `::before` | enlarged hit area or highlight, transparent |
| `[data-slot="input-control"]`, `[data-slot="input-group"]` | `::before` | input frame |
| `[data-slot="popover-popup"]`, `[data-slot="tooltip-popup"]` | `::before` | popup frame |
| `[data-slot="select-icon"]`, `[data-slot="separator"]` | `::before` | divider line |
| `[data-slot="sidebar-rail"]` | `::after` | resize line |
| `[data-in-view]` (minimap), minimap buttons | `::after`, `::before` | marks |

Free in every view surveyed: `html`, `body`, `#root`, `[data-slot="sidebar-wrapper"]`,
`[data-slot="sidebar-inset"]`, `[data-slot="sidebar-inner"]`, `[data-chat-column]`,
`[data-chat-canvas]`, `[data-chat-header]`, `[data-workspace-area="conversation"]`,
`.messages-timeline-scroll`, `li[data-thread-item]`, `[data-sidebar-row]`, timeline rows,
`[data-user-message-bubble]`, `.chat-markdown`, `.chat-markdown-codeblock`,
`[data-changed-files-state]`, `[data-thread-details-card]`, `[data-chat-composer-surface]`,
dialog, alert-dialog, command-dialog and menu popups. `[data-thread-details-card]` has
`contain:paint`, so a pseudo-element cannot leave its box.

## Opaque layers (they hide a wallpaper on `body`)

Solid canvas colour unless noted. Depth is the nesting level.

| Layer | Views |
| --- | --- |
| `html`, `body` | all |
| `[data-slot="sidebar-inner"]` (colour and gradient image) | all |
| `main[data-slot="sidebar-inset"]` (colour and image), and its first child `div` | all |
| `[data-workspace-area="conversation"]` | all chat views |
| `[data-timeline-loading]` | new-thread screen |
| `[data-chat-header]` | all chat views |
| `aside[data-workspace-area="terminal"]` and two inner `div`s | terminal open |
| `[data-workspace-area="panel"]`, its content `div`, `diffs-container`, the file tree `aside` and its `div` | right panel open |
| settings `[data-slot="dialog-popup"]`, `nav[data-workspace-area="settings-nav"]` | settings |

Translucent: `[data-thread-details-card]`, menu and popover popups, `[data-slot="settings-group"]`
(alpha 0.4), the composer (through `composer-shell::before`), dialog backdrops.

## Scrollbars

Native ones. The app styles `::-webkit-scrollbar` and `::-webkit-scrollbar-thumb` and uses
`scrollbar-gutter:stable` (the timeline reserves 28 px in total); a theme's
`::-webkit-scrollbar` rules apply. `[data-slot="scroll-area-scrollbar"]` and
`[data-slot="scroll-area-thumb"]` did not appear in any surveyed view; only
`[data-slot="scroll-area-viewport"]` does (sidebar list, details card).

## Where reference.md is out of date for 0.1.11

- Backslashes: only a declaration is dropped, and only when a backslash is left outside a
  quoted string after parsing. `content:"\A"` and `"\201C"` work. See `docs/techniques.md`.
- `[data-placeholder]`, `[cmdk-item]`, `.xterm`: gone.
- `[data-slot="scroll-area-scrollbar"]`, `[data-slot="scroll-area-thumb"]`: not found.
- `[data-slot="menu-popup"]` and `menu-item` cover button menus only. The thread actions and
  right-click menus are `[data-context-menu]` without `data-slot`.
- Settings is a `dialog-popup` modal (`[data-app-modal]`), so dialog styling hits it.
- The command palette is `[data-slot="command-dialog-popup"]` with `command-item`.
- New row kind `thinking`; `work-live` and `working` still exist.
- Timeline rows carry `data-message-role` themselves and have no `contain`.
- New hooks worth using: `[data-changed-files-header]`, `[data-approval-detail]`,
  `[data-slot="composer-banner"]`, `[data-pending-user-input-toggle]`, `[data-slot="alert"]`,
  `[data-user-message-attribution]`, `[data-slot="settings-group"]`, `[data-slot="settings-row"]`,
  `[data-settings-section]`, `[data-theme-library-card]`, `[data-context-menu]`,
  `[data-model-picker-*]`, `data-testid="sidebar-working-header"`.
- Opaque layers: reference.md's list lacks `[data-slot="sidebar-inner"]`,
  `[data-workspace-area="conversation"]` and `[data-chat-header]`; `#root` and
  `[data-slot="sidebar-wrapper"]` were already transparent here.
- Not checked here: the `--contrast-*` variables, `[data-chat-column-maximized-away="true"]`
  behaviour, `[data-browser-surface-slot]`, the anchor-positioning and 3D notes.
