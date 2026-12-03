# The demo harness

A private copy of T3 Code (the box's own build, 0.1.13 at present), driven by headless Chrome, so an
agent can see a theme. It never touches the box's own T3 (`~/.t3`, port 3773): every T3 command runs
the real binary `/usr/local/libexec/t3` with `T3CODE_HOME=<demo home>` and `--base-dir <demo home>`,
and the code refuses any home outside `/home/agent/work/t3-wow-demo`.

Run everything from the repo root. Give every agent its own `--instance` name.

To drive another T3 build (the nightly, which the desktop app's nightly channel matches), set
`T3_WOW_T3_BIN=/path/to/t3` and use an instance name of its own (`--instance nightly`): a newer
build migrates the instance's data forward, so never go back to the older build with the same
instance. A nightly is the release archive `t3-<version>-linux-x64.tar.gz` from
`github.com/pingdotgg/t3code/releases` (`npm view t3 dist-tags` names the version; check the
archive against the release's `SHA256SUMS`), unpacked under the home folder. On this box:
`~/tools/t3-nightly/<version>/t3`.

## Commands

```bash
# once per box (already done; ~2.5 min, 9 small agent turns on claude-haiku-5-5)
node tools/demo.mjs setup            # --reseed rebuilds the template; existing instances keep their old copy

# screenshots: publishes the theme to that instance only, then shoots each view
node tools/demo.mjs shot theme/wow-azeroth.json new thread rich panels --instance mine
node tools/demo.mjs shot theme/wow-azeroth.json thread --instance mine --state Working
node tools/demo.mjs shot theme/wow-azeroth.json new --instance mine --width 2560 --height 1080 --scale 1 --out /some/dir

# one real agent turn on the spare thread, frames while it works and 0.1 s to 4 s after it ends
node tools/demo.mjs turn theme/wow-azeroth.json --instance mine

# run a probe in the page after a view (the file is the body of an async function; return a value)
node tools/demo.mjs eval theme/wow-azeroth.json tools/probes/opaque.js thread --instance mine

# run a Playwright script: hover, scroll, resize, measure
node tools/demo.mjs run theme/wow-azeroth.json my-script.mjs --instance mine

node tools/demo.mjs list
node tools/demo.mjs stop mine        # or: stop --all
```

Options: `--instance <name>` (required), `--out <dir>`, `--width 1600 --height 1000 --scale 2`
(defaults), `--state <Word>`, `--reduced-motion`.

The theme id is the JSON file's basename. The image sits beside it as
`<same basename>.webp|png|jpg` and is copied to the instance's `userdata/themes/` before
`t3 theme set <file> --id <id>` runs.

## Views

| View | Shows | Files |
| --- | --- | --- |
| `new` | New-thread screen | `new` |
| `thread` | "Add a Celsius option": user bubble, work log fold, reply with inline code and a code block, details card | `thread` |
| `rich` | "Forecast style guide": h2, a divider (---), a picture, h3, bullets with a nested one, numbered list, table, blockquote, link, bold, italic, code block | `rich` (top), `rich-end` |
| `plain` | Short thread: two questions, two one-line replies | `plain` |
| `failed` | Failed thread: error alert, reasoning row, command row, provider error | `failed` |
| `panels` | Terminal drawer and right panel open; Diff tab, then `forecast.ts` with the file tree | `panels` |
| `menu` | Model picker (a popover with a combobox list) | `menu` |
| `settings`, `settings-appearance` | Settings > General, Settings > Appearance | same |
| `dialog` | Delete confirmation, then Settings > Appearance > Add theme | `dialog-alert`, `dialog` |
| `tooltip` | Tooltip on a header toggle | `tooltip` |
| `palette` | Command palette (Ctrl+K) | `palette` |
| `sidebar-variants` | Card rows, Labs "boring sidebar" folder rows, two-line folder rows; settings restored after | `sidebar-cards`, `sidebar-boring`, `sidebar-boring-two-line` |
| `input` | A live question from the agent (banner on the composer) | `input` |
| `approval` | A live file-change approval request (inline in the timeline) | `approval` |

With no views, `shot` takes `new thread rich panels`. Each shot is `<name>.png` plus
`<name>.jpg` (at most 1600 px wide; read that one). With `--state`, names get `-<word>`.

`input` and `approval` need a real pending request, which T3 cancels when its server stops. The
first use after an instance's server starts sends that thread one small turn (10 to 20 s, a
fraction of a cent); later shots reuse it while the server lives.

`--state <Word>` rewrites the status word in the shown thread's sidebar row `aria-label`
(`Title, Word, project`), which is all T3 exposes and what theme selectors match. The row's
visible pill text and icon do not change. Words: Working, Connecting, Approval, Input, Request,
Waiting, Failed, Limited, Done, Completed, Woke.

## Scripts for `run`

```js
export default async ({ page, views, shot, fakeState, openThread, setPanel, threads, theme, outDir, base, warnings }) => {
  await views.thread();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.locator("[data-thread-item]").first().hover();
  await shot("row-hover");            // privacy-checked, saved as <out>/row-hover.png and .jpg
  return page.evaluate(() => getComputedStyle(document.body).backgroundSize);   // printed
};
```

`openThread(role)` takes `edit`, `rich`, `plain`, `spare`, `failed`, `input`, `approval`.
`tools/probes/survey-all.mjs` is a full example.

## Probes (`tools/probes/`)

| File | Prints |
| --- | --- |
| `survey.js` | every `data-*` hook and `aria-label` with counts and the first box |
| `selectors.js` | counts for the hooks the theme's CSS relies on (0 where the part is on screen: the hook is gone) |
| `skeleton.js` | the element tree under the main hooks, without Tailwind classes |
| `pseudo.js` | elements that already draw `::before` or `::after` |
| `opaque.js` | large layers that paint a background (they hide a wallpaper) |
| `states.js` | each sidebar row's `aria-label` |
| `installed-css.js` | the theme CSS as T3 installed it, after its filter |
| `survey-all.mjs` | runs the first four in every view (`run`, not `eval`) |

## What T3 drops

Every themed command compares the CSS you sent with the sheet T3 installed and prints, on
stderr, each declaration and at-rule its filter removed
(`warning: T3's CSS filter dropped 3 of 412 declarations: …`). It also warns when the CSS is
over 100,000 characters, when `t3 theme set` stored different CSS, when the page never got the
sheet, and when the image did not load in 20 s. If `t3 theme set` rejects the file, the command
stops with T3's error. Two things it cannot see: declarations the browser's own parser rejects
(invalid values), and `@import`, which the parser removes before the filter (there is a
separate warning for that).

## Instances

```
/home/agent/work/t3-wow-demo/
  template/            seeded once by setup: home/ (T3 data), ironforge-weather/ (git repo), threads.json
  inst-<name>/         a copy of the template with its own home/, project, server.log, run.json (pid, port)
  shots/<name>/<id>/   default output
  proof/, survey/      evidence for docs/techniques.md and the first docs/hooks.md survey (0.1.11)
```

- An instance is created on first use (copy, then the project path is rewritten in its sqlite)
  and its server starts on a free port, detached, and stays up for later commands. It dies when
  the box sleeps or restarts; the next command starts it again.
- Instances share nothing: own data, own project copy, own port, own browser. Two were run at
  the same time (a `turn` on one, `shot` on the other) without interference.
- Commands on the same instance queue behind a lock file. A theme is published per instance, so
  two agents sharing one instance would overwrite each other's theme: don't share.
- To reset an instance: `stop <name>`, delete `inst-<name>`.

## Seeded threads

| Role | Title | How it was made |
| --- | --- | --- |
| `edit` | Add a Celsius option | CLI turn (read only), then the edit request typed in a real browser |
| `rich` | Forecast style guide | CLI turn asking for every Markdown element |
| `plain` | What does units.ts export? | CLI turn, then a browser follow-up |
| `spare` | Turn test bench | CLI turn; `turn` sends its test turns here |
| `input` | Choose the default unit | CLI turn that stops at an AskUserQuestion |
| `approval` | Write the travel notes | CLI turn in a supervised thread that stops at a file-write approval |
| `failed` | Summon the weather elemental | CLI turn that kills its own agent process (`Provider error`) |

A fresh demo home needs no provider setup: the Claude provider works through the box's managed
settings. An unknown model is refused before a thread exists, which is why the failed thread
kills its agent instead.

## Privacy

The server is named "Stormwind" (a fake `hostnamectl` on its PATH), terminals run bash with the
prompt `adventurer@stormwind <dir> $` and no user dotfiles, and git uses a demo identity. In the
page, text nodes and `title`, `aria-label`, `placeholder`, `alt` and `value` attributes are
scrubbed of the hostname, the home folder, the user name in path and login positions, and the
git author's name and address. Each shot is checked again first and is not saved if anything
remains. The bare word "agent" is not replaced, because T3's own interface uses it. The terminal
is a canvas and cannot be checked, so `panels` only types `clear; git status --short`; don't
type commands that print paths. `failure.png` in an instance folder is not checked: keep it
local.

## How long things take

| Step | Time |
| --- | --- |
| `setup` | about 2.5 min |
| First command on a new instance (copy and server start) | about 10 s extra |
| Publish theme, open the app, wait for the theme | 6 to 8 s per command |
| Each view | 3 to 6 s; `panels` 12 s; `sidebar-variants` 22 s |
| `turn` | about 35 s |

## Known limits

- Web app in Chrome 158 on Linux only: no desktop window chrome, no macOS fonts. The game fonts
  are not installed here, so font fallbacks are what you see.
- The right panel's Browser surface (a native view in the desktop app) is not covered.
- Real states for Connecting, Limited, Woke and Completed were not produced; use `--state`.
- A thread you have opened shows no status word in its row; "Done" stays on threads that
  finished and were not opened since.
- `turn` frames are named with the real capture time; a screenshot takes 0.1 to 0.3 s, so
  frames closer together than that are not possible.
- The seeded text differs after `setup --reseed`, because the turns are real.
