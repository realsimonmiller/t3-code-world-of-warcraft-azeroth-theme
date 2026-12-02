# For the authors of a part

You are styling one part of T3 Code so it looks like the World of Warcraft game screen, using
Blizzard's real interface art. The foundation is built: wallpaper, window frames, fonts, controls.
You make the inside of your part look like the game.

## Read first

1. `PLAN.md`, section 4: what each part of the app becomes.
2. `docs/build.md`, all of it: the rules of the road, the sprite macros, shared tokens and primitives.
3. `docs/hooks.md`: the confirmed selectors for your area, and which elements already use `::before`/`::after`.
4. `docs/wow-ui-reference.md`: the game's real colours, fonts, sizes and visual rules. Calibrate from it, not from memory.
5. Real game screenshots: `/home/agent/work/_ref/wow-ui-screens/` (`index.md` lists them). Look at the ones for your area before you write CSS, and compare against them after.
6. The art: `assets/manifest/*.json` (names, sizes, slices) and the contact sheets in `docs/contact-sheets/` (vanilla-frames-*, vanilla-hud-*, and hud-* for the effects art in `fx`). Look at the sheets to choose pieces.
7. `src/css/00-base.css`: what already applies to your area.

## Your files

- `src/css/NN-<part>.css`: yours alone.
- `src/art/<part>.json`: sprite options for sprites you introduce (`{ "group/name": { … } }`, see `docs/build.md`). Do not edit `src/art.json`.
- Nothing else. Not `00-base.css`, not another part's file, not the manifests, not `theme/`. If a base rule is wrong for your part, write your own in your file and name the base rule in your report so it can be deleted there. Do not run `git add` or `git commit`. Do the work yourself, no sub-agents.

## Build and look

Other authors are working at the same time in the same folder, so build to a private folder and use your own demo instance, both named after your part:

```bash
cd /home/agent/.t3/projects/t3-wow-theme
node tools/build.mjs --quiet --out /home/agent/work/t3-wow-demo/out-<part>
node tools/demo.mjs shot /home/agent/work/t3-wow-demo/out-<part>/wow-azeroth.json thread rich \
  --instance <part> --out /home/agent/work/t3-wow-demo/shots-<part>
```

- The build joins every part's file, so you will see the others' unfinished work around yours. Ignore it. If someone else's file breaks the build, add `--parts 00-base,NN-<part>` to build only the base and yours.
- Never build into `theme/` and never use another instance name.
- Read the `.jpg` after every pass. For detail, crop the `.png` with ImageMagick and read the crop: judge crispness, seams and alignment at 2x, not from the small picture.
- `docs/harness.md` lists the views, `--state <Word>` for thread states, `turn` for a real agent turn, and `eval`/`run` for measuring and for hover, scroll or resize.
- When you are done: `node tools/demo.mjs stop <part>`.

## The bar

"This is the game", not "inspired by the game".

- Real textures at native scale, crisp at 2x. Where a real texture exists, do not imitate it with a gradient.
- Gold (`--g`) for names and controls, white for content. Dark surfaces are textured and sit inside drawn rims. Hover adds light; selection is a soft gold band.
- Text stays comfortable: the person works in this app all day. Check contrast on every surface, over the bright parts of the wallpaper too.
- Restyle, do not hide: every T3 control keeps working and stays recognisable. Decorations get `pointer-events:none`.
- Every state of every element you touch: hover, pressed, selected, disabled, focus, empty, long text, narrow width.
- Motion only inside `@media (prefers-reduced-motion:no-preference)`.
- No backslashes. Atlas art (`%spr %at %fit %top %bot %lft %rgt %v3 %h3`) costs no data budget; data URIs (`%9 %tile %img`) do. Prefer the atlas.
- Stay inside your character budget and your share of the data-URI budget (both in your brief). `theme/report.txt` in your out folder shows where you stand.

## Report back (under 250 words)

What you built, mapped to the plan's rows for your part. What you could not do and the nearest thing you did. Base rules to delete. Characters and data-URI characters used. What you are unhappy with. Absolute paths of your three best screenshots.
