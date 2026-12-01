# DOM hooks the theme uses (T3 Code 0.1.13 and the 0.1.14 nightly)

The hooks `src/css/*.css` selects on, by part of the app. Each one was checked on 1 December
2026 in both supported client bundles (`/opt/t3/0.1.13/client/assets/*.js` and the nightly
0.1.14-nightly.20261130.5479). Many attributes are not written out in the minified code: look
for the camelCase form too (`dataset.contextMenu` gives `[data-context-menu]`, the Markdown
renderer's `dataInlineCode` gives `[data-inline-code]`) and for templates
(`sidebar-${marker}` gives `sidebar-working-header`).

Sizes and boxes from the first survey (T3 0.1.11, no theme) are left out: the theme reshapes
most of these elements. To measure in the running app, use the probes in `tools/probes/`
(`docs/harness.md`). Tailwind classes are left out on purpose; only the class hooks listed here
are stable-looking.

## Layout

| Hook | What |
| --- | --- |
| `html[data-theme-id="<id>"][data-chat-width]` | the theme id is on `<html>` |
| `[data-slot="sidebar-wrapper"]` | the whole window; also `[data-sidebar-state="expanded"\|"collapsed"]` |
| `[data-slot="sidebar"]` > `[data-slot="sidebar-container"]` > `[data-app-sidebar]` | the sidebar; the theme's sidebar rules all sit under `[data-app-sidebar]`, because settings reuses T3's sidebar parts |
| `[data-slot="sidebar-inner"]` | paints the sidebar (colour and a gradient image) |
| `[data-slot="sidebar-rail"]` | resize handle, `aria-label="Resize Sidebar"`; draws its line with `::after` |
| `[data-sidebar-control]` | the box around the sidebar toggle (`button[aria-label="Toggle main sidebar"]`) |
| `main[data-slot="sidebar-inset"]` | everything right of the sidebar |
| `[data-chat-column]` > `[data-chat-canvas]` | the chat column |
| `header[data-chat-header]` | the top bar of a thread |
| `[data-workspace-area="conversation"]` | `role="region"`, `aria-label="Conversation"` |
| `[data-chat-composer-overlay]` | bottom band the composer floats in |
| `[data-workspace-area="terminal"]` = `aside[data-thread-terminal-drawer]` | only while open |
| `[data-workspace-area="panel"]` | right panel, only while open |
| `[data-workspace-area="settings"]`, `"settings-nav"` | inside the settings modal |
| `[data-workspace-titlebar-controls]` | the window buttons top right (position fixed) |

## Sidebar

- Header group `[data-slot="sidebar-group"]` (without `role`): search
  `input[aria-label="Search threads"]` in `[data-slot="input-control"]`, then icon buttons
  `[data-sidebar="menu-button"]` (`Add project`, `New thread`). Top left:
  `a[aria-label="T3 Code home"]`. "No threads found" is a `p` in a `[data-slot="sidebar-group"][role]`.
- List: `[data-slot="sidebar-content"]` with a `[data-slot="scroll-area-viewport"]`.
- Footer `[data-slot="sidebar-footer"]`: `ul` of `li`, each holding a
  `[data-sidebar="menu-button"]` (`Settings`, `Pull requests`, `Issues`, `Usage`).
- `[data-slot="project-monogram"]`, one per folder header and one in the breadcrumb.
- Pinned thread: `[role="img"][aria-label="Pinned"]`; while hovered it is
  `button[aria-label="Unpin thread"]`. Row action `button[aria-label="Settle thread"]` on hover.
- Search hits are `[role="option"][aria-label]` (`[aria-selected="true"]` for the keyboard pick).

Rows (`li[data-thread-item]` > the row, `[data-sidebar-row]`):

| Variant | Hook |
| --- | --- |
| Card (default) | `div[role="button"][data-sidebar-row][data-testid="sidebar-row-card"]` |
| Draft (an unsent new thread) | `[data-testid="sidebar-draft-row"]` |
| Folder (Labs "Boring sidebar", one or two lines) | `[data-testid="sidebar-row-folder"][data-sidebar-parent]` under `li[data-testid="sidebar-project-folder"]` |
| Slim (settled threads) | `[data-testid="sidebar-row-slim"]` |
| Shelf headers | `li[data-testid="sidebar-working-header"]`, `"sidebar-snoozed-header"`, `"sidebar-settled-header"`, `"sidebar-pinned-header"` (the theme takes them all with `li[data-testid$=-header]`); toggles `button[data-testid="sidebar-<shelf>-shelf-toggle"]` |
| Empty markers | `"sidebar-pinned-divider"`, `"sidebar-active-placeholder"`, `"sidebar-settled-placeholder"` |

- Selected row: `[data-sidebar-row][aria-current="page"]`.
- Inside a card: plain `div` lines (project and status, title, branch and agent icon) with no
  hooks; the status pill is an unhooked `span` holding a `svg.lucide`.
- A thread that starts working moves into the Working shelf and stays there for a few seconds
  after it finishes.

### Thread state

The only hook is a word in the row's `aria-label`, built as `[title, status, project]` joined by
`, `: `Title, Word, project`. A thread you have opened and that is at rest has no word:
`Title, project`. The theme matches `[aria-label*=", Word,"]`.

| Word | The theme shows |
| --- | --- |
| `Working`, `Connecting` | grey `?` |
| `Approval`, `Input`, `Request`, `Waiting` | gold `!` |
| `Done`, `Completed`, `Woke` | gold `?`, title in green |
| `Failed`, `Limited` | skull (and the low-health glow in `70-fx.css`) |

In the open thread, working shows as `[data-timeline-row-kind="working"]` or `"work-live"` (the
cast bar keys on both), and the composer's submit button becomes
`button[aria-label="Stop generation"]`.

### The stage label

Beside the wordmark: `span[data-slot="badge"][data-environment-identification="pill"]` with the
text "Nightly" (or "Dev"). Nothing tells the two labels apart. A release build has none.

### The update button in the footer

When T3 has an update to offer, the footer's `ul` gets one more `li` that holds no
`[data-sidebar]`: a plain round `button[aria-label="Update 1 provider"]`. While an update runs the
`li` is a container around a `div` with an invisible full-size `button`, a label and an action
link, and a `span` with the icon or a countdown ("5s"). Select the `li` with
`li:not(:has(>[data-sidebar]))` and style its only child. Its dialog ("Update 1 machine?") is an
`alert-dialog-popup` with a table between `alert-dialog-header` and `alert-dialog-footer`. Read
from the 0.1.13 client code and Simon's screenshots; the harness has no update on offer.

## Header

`header[data-chat-header]` > `nav[aria-label="Thread breadcrumb"]` > `ol` > `li` (project, with
monogram), `li` (the slash), `li[aria-current="page"]` > `h2` (title). The title is a button
`[aria-label="Thread actions for <title>"]` with `[data-thread-title-chevron]`.

On the new-thread screen the page holds `[data-inline="true"]` with an `h1` and
`[data-draft-project-trigger]` instead.

Right side: `[data-workspace-titlebar-controls]` > `[data-panel-layout-controls]` with
`[data-slot="toggle"]` buttons `Toggle thread details panel`, `Toggle terminal drawer`,
`Toggle right panel` (`[data-right-panel-toggle]`). State: `aria-pressed="true"` and
`[data-pressed]`.

## Conversation

- Scroller: `.messages-timeline-scroll`; each row sits in a `.messages-timeline-row-frame`.
- Rows: `div[data-timeline-row-kind][data-timeline-row-id]`, direct hook for everything.

| `data-timeline-row-kind` | What |
| --- | --- |
| `message` | a user or assistant message; the same element carries `[data-message-role="user"\|"assistant"]` and `[data-message-id]` |
| `turn-fold` | the "Worked for 15s" line, a button that unfolds the work log |
| `work-toggle` | the line that shows or hides the work entries folded away in a run |
| `work` | one finished work-log entry; inner `[data-v2-item-type]` |
| `working` | "Working for 12s", only during a turn |
| `work-live` | the live work entry during a turn |
| `thinking` | "Thinking" row during a turn |

- `[data-v2-item-type]` values the theme colours: `reasoning`, `command_execution`, `error`,
  `system_notice`, `approval_request`.
- User message: `[data-user-message-bubble]` > … `[data-user-message-body]`. A message sent by
  the CLI or another agent is a collapsed pill with `[data-user-message-attribution]` around the
  bubble.
- Assistant message: `[data-message-role="assistant"] .chat-markdown` with plain `h1`–`h4`, `ul`,
  `ol`, `table`/`th`/`td` (with a `Copy table` button), `blockquote`, `hr`, `img`, `a`, `strong`,
  `code[data-inline-code]`.
- Cited text: `[data-assistant-citation-chip]` with `[data-slot="context-chip-label"]`.
- Code block: `.chat-markdown-codeblock[data-language]` > `.chat-markdown-codeblock-header`, then
  `pre`. `data-language` is whatever the fence names (`ts`, `typescript`, `bash`, …; the
  milestone effects use `fx-levelup`, `fx-bosskill`, `fx-legendary`).
- Approval request: inline in the timeline, not a dialog.
  `div[data-v2-item-type="approval_request"][role="group"][aria-label="File change approval"]`
  with `code[data-approval-detail]` and `[data-slot="inline-button"]` x2 (Decline, Approve).
- Failure: `[data-slot="alert"][data-variant="error"]` (with `alert-description`) at the top of
  the canvas, and a `[data-v2-item-type="error"]` row.
- Queued messages (written while the agent works): `section[data-thread-queue]` at the end of
  the timeline, `ol > li[aria-label^="Queued message"]`, each a dashed box (`li > div:first-child`)
  with "Send now", `Edit queued message` and `Remove queued message` under it.
- "Scroll to end" button: `[data-scroll-to-end]`.
- Minimap: `[data-minimap-strip]` marks.
- New-thread screen: `[data-timeline-loading]` covers the canvas.

## Composer

```
.chat-composer-lane
  [data-chat-composer-stack]
    form[data-chat-composer-form] = [data-slot="composer-host"] = [data-slot="composer-shell"]
      [data-slot="composer-banner-attachment"]          holds the question banner, if any
      [data-chat-composer-main-surface]
        [data-chat-composer-surface]                    the visible box
          [data-chat-composer-body]
            [data-testid="composer-editor"]             .composer-tiptap, role="textbox"
          [data-chat-composer-footer]
            button[aria-label="Attach files"]
            [data-chat-composer-actions="right"]
              [data-chat-composer-controls="footer"]    model picker and context controls
              button[aria-label="Start voice input"]
              button[type="submit"][aria-label="Submit message"]
```

- `[data-slot="composer-shell"]`'s last child is the checkout, branch and access row; the theme
  moves it above the edit box.
- A paused thread shows `button[aria-label="Resume thread"]` in place of submit; during a turn it
  is `Stop generation`; a question turns submit into a worded button without `aria-label`.
- `button[aria-label="More composer controls"]`; controls carry `[data-composer-control-label]`;
  the model picker's icon is `[data-chat-provider-model-picker-icon]`.
- The context meter: an element with `aria-label^="Context: "` ("Context: 42% used"), in the
  thread details. The theme moves its second `span` onto the experience bar.
- Question from the agent: `[data-slot="composer-banner"]` with `[data-slot="composer-banner-content"]`,
  options as `button[aria-pressed]`.
- `[data-slot="composer-context-strip"]` under the composer.
- Slash and mention lists: `[data-composer-command-drawer]`.
- The model menu: `[data-slot="popover-popup"][data-chat-composer-floating-layer]` with
  `[data-model-picker-content]` and `[data-model-picker-effort]` (`button[data-effort-row]`). Its last
  row: `div[role="radiogroup"][aria-label="Fast Mode"]` (Standard, Fast; only for models that have
  it), a round `button[aria-pressed]` (Ultracode) and the access menu
  `button[data-composer-permissions-trigger]`.
- The nightly centres the new-thread composer with `[data-chat-composer-overlay]` as a column and
  a `::before` spacer; 0.1.13 uses a row with `items-center`. The theme overrides both.

## Thread details card

`aside[aria-label="Thread details"]` > `div[data-thread-details-card]`: `overflow:hidden`,
`contain:paint`, translucent with `backdrop-filter`. Inside: `section[aria-label="Workspace"]`,
`section[aria-label="Version Control"]`, rows `[data-composer-context-control]` with values in
`[data-composer-label]`, `[data-slot="select-label"]`, and `[data-open-favorite-editor]` (the
open-in-editor button, empty until an editor is found). It is hidden while the right panel is open.

## Right panel

`[data-workspace-area="panel"]` > `[role="separator"]` (the resize handle),
`[data-right-panel-tabbar]` > `[data-right-panel-tab-list]` with tabs
`[data-active-tab="true"|"false"]` and `button[aria-label="Add panel surface"]`; then
`[data-right-panel-surface-content]`.

- File and diff surfaces: `[data-surface-subheader]` (breadcrumb `nav`, a
  `[data-slot="toggle-group"]`, `[data-slot="separator"]`), the code in `.diff-render-surface` /
  `.file-preview-virtualizer`, the file tree in an `aside`. Code and tree internals are custom
  elements; style them with colour roles and the `--trees-*` variables.
- The Browser surface is a native view in the desktop app: no transforms or margins on the panel.

## Terminal drawer

`aside[data-thread-terminal-drawer][data-workspace-area="terminal"][aria-label="Terminal"]`. The
terminal is one `canvas` (there is no `.xterm` element). Tools are `[data-slot="popover-trigger"]`
buttons; the terminal list's tabs have the Tailwind group `group/tab` (`bg-accent` when selected).

## Menus, popovers, dialogs, tooltips

| What | Popup hook | Items |
| --- | --- | --- |
| Button menus | `[data-slot="menu-popup"][role="menu"]` | `menu-item`, `menu-checkbox-item`, `menu-radio-item`, `menu-sub-trigger`, `menu-separator`, `menu-label` |
| Thread actions menu and row right-click | `[data-context-menu][role="menu"]`, **no `data-slot`** | `button[role="menuitem"]`; `[data-context-menu-separator]`, `[data-context-menu-chevron]` |
| Popovers (model picker) | `[data-slot="popover-popup"]` | see Composer |
| Select | `[data-slot="select-popup"]` | `select-item`, `select-group-label` |
| Combobox, autocomplete | `[data-slot="combobox-popup"]`, `"autocomplete-popup"` | `combobox-item`, `autocomplete-item`, `autocomplete-group-label` |
| Command palette (Ctrl+K), Add project | `[data-slot="command-dialog-popup"][data-command-palette]` | `command-item` (`[data-highlighted]`, `[data-active="true"]`), `command-group-label`, `command-footer` |
| Confirmation | `[data-slot="alert-dialog-popup"]` with `-header`, `-title`, `-description`, `-footer`, `-close` | |
| Dialog | `[data-slot="dialog-popup"]` with `dialog-backdrop`, `dialog-header`, `dialog-title` | |
| Tooltip | `[data-slot="tooltip-popup"]`; triggers `[data-slot="tooltip-trigger"]` | |
| Toasts | `[data-slot="toast-viewport"] > div` | `toast-title`, `toast-description`, `toast-close` |

- Open state: `[data-open]` on popup and backdrop; triggers get `[data-popup-open]`.
- Item states: `[data-highlighted]`, `[data-selected]`, `[data-disabled]`, `[aria-checked="true"]`.

## Settings

Settings is a modal over the app, not a page: `div[data-app-modal]` = `[data-slot="dialog-popup"]`
on a `dialog-backdrop`. A dialog opened from it (Add theme) is a second `[data-slot="dialog-popup"]`.

- Nav: `nav[data-workspace-area="settings-nav"]`, items `[data-sidebar="menu-button"]`
  (`[data-active="true"]` for the open page).
- Page: `[data-workspace-area="settings"]` > `[data-slot="settings-group"]` boxes of rows.
- Controls: `[data-slot="switch"]` with `switch-thumb` (`[data-checked]`), `[data-slot="checkbox"]`,
  `[data-slot="select-trigger"]` with `select-icon`, `[data-slot="input"]` in
  `[data-slot="input-control"]` or `input-group`, `[data-slot="button"]`,
  `[data-slot="collapsible-trigger"]`, `kbd[data-slot="kbd"]`, `input[type="range"]`.
- Appearance: `[aria-label="Appearance mode"]` and theme cards `[data-theme-library-card]`.

## Elements that already use a pseudo-element

From the 0.1.11 survey without a theme (`tools/probes/pseudo.js`); not re-measured since. A theme
that takes one of these over replaces what the app drew.

| Host | Pseudo | App's use |
| --- | --- | --- |
| `[data-slot="composer-shell"]` | `::before` | the composer's translucent fill |
| `[data-slot="composer-host"]` | `::after` (and `::before` on the new-thread screen and with a banner) | overlay, transparent at rest |
| `[data-chat-composer-main-surface]` | `::after` | overlay |
| `[data-slot="composer-banner"]` | `::before`, `::after` | banner frame |
| `[data-slot="button"]`, `[data-slot="toggle"]`, icon buttons with `[data-slot="tooltip-trigger"]`, `[data-slot="menu-trigger"]`, `[data-slot="popover-trigger"]`, `[data-slot="select-trigger"]`, `[data-slot="alert-dialog-close"]` | `::before` | enlarged hit area or highlight, transparent |
| `[data-slot="input-control"]`, `[data-slot="input-group"]` | `::before` | input frame |
| `[data-slot="popover-popup"]`, `[data-slot="tooltip-popup"]` | `::before` | popup frame |
| `[data-slot="select-icon"]`, `[data-slot="separator"]` | `::before` | divider line |
| `[data-slot="sidebar-rail"]` | `::after` | resize line |
| minimap marks and buttons | `::after`, `::before` | marks |

`[data-thread-details-card]` has `contain:paint`, so a pseudo-element cannot leave its box.

## Opaque layers (they hide a wallpaper on `body`)

From the same survey (`tools/probes/opaque.js`). Solid canvas colour unless noted.

| Layer | Views |
| --- | --- |
| `html`, `body` | all |
| `[data-slot="sidebar-inner"]` (colour and gradient image) | all |
| `main[data-slot="sidebar-inset"]` (colour and image), and its first child `div` | all |
| `[data-workspace-area="conversation"]` | all chat views |
| `[data-timeline-loading]` | new-thread screen |
| `[data-chat-header]` | all chat views |
| `aside[data-workspace-area="terminal"]` and two inner `div`s | terminal open |
| `[data-workspace-area="panel"]`, its content, the code and the file tree | right panel open |
| settings `[data-slot="dialog-popup"]`, `nav[data-workspace-area="settings-nav"]` | settings |

Translucent: `[data-thread-details-card]`, menu and popover popups, `[data-slot="settings-group"]`,
the composer (through `composer-shell::before`), dialog backdrops.

## Scrollbars

Native ones. The app styles `::-webkit-scrollbar` and `::-webkit-scrollbar-thumb` and uses
`scrollbar-gutter:stable`; a theme's `::-webkit-scrollbar` rules apply.
`[data-slot="scroll-area-viewport"]` (sidebar list, details card) is the scroll area the theme
styles; the scroll area's own scrollbar and thumb slots exist in the code but did not appear in
any surveyed view.

## Gone

Hooks earlier notes or the theme used that neither 0.1.13 nor the nightly renders:

- The changed-files card: `[data-changed-files-state]`, `[data-changed-files-header]`,
  `[data-changed-file-row]`. Dropped from the theme in the trim of 1 December.
- `[data-theme-selected]` on `<html>`.
- The sidebar's `Filter threads by project` button.
- `[cmdk-item]` and `.xterm` (already gone in 0.1.11; `00-base.css` still names `.xterm` in its
  monospace rule, which costs nothing).
