# Wallpaper: candidates and choice

All candidates come from Blizzard's official press site (blizzard.gamespress.com). Each is a press-kit asset
Blizzard publishes for media use: in-game environment screenshots, zone concept paintings or postcards. None has
a logo, title or text baked in.

**About the source URLs.** The press site serves downloads from an Azure blob
(`fservus20221227.blob.core.windows.net/files/BlizzardLive/...`), and each download link carries a signature that
expires after a few hours. A link without the signature returns 404. So each row gives the press-kit page, which
lists the file, and the file's path on the blob. To download it again, open the page and use the file's link.

Contact sheets: `docs/contact-sheets/wallpaper-1.jpg` has the 16:9 crops. `docs/contact-sheets/wallpaper-2.jpg`
has the legibility mocks (1600×1000: stone sidebar 260 px, parchment 720 px from y 90 to 780, action bar 720×110,
top-right card 300×240). Originals, crops and mocks are in `assets/raw/wallpapers/` (git-ignored).

## Candidates

| Slug | What it shows | Original | Source (press kit page → file path on the blob) | Why it is official | Crop notes |
| --- | --- | --- | --- | --- | --- |
| `khazalgar-hallowfall-concept` | Hallowfall (Khaz Algar, The War Within): Arathi timber house on a cliff, rope bridge, distant city and light shaft under a giant crystal | 6715×3719 JPG | https://blizzard.gamespress.com/World-of-Warcraft-The-War-Within-Zones-Deep-Dive-Assets → `2024/07/100303-97489b75/WoW_The_War_Within_Concept_Hallowfall.jpg` | Blizzard press kit, "Concept" zone art for TWW | Full height, centred (6612×3719 → 2560×1440, ×0.39). The house and stairs land in the right gap and the light shaft in the top-left gap. |
| `quelthalas-eversong-006` | Eversong Woods (Quel'Thalas, Midnight): golden autumn trees, blood-elf spire, tall clouds, blue sky | 3840×2160 JPG | https://blizzard.gamespress.com/midnightreveal → `2025/08/190050-39c70aa9/WoW_Midnight_GamescomReveal_Eversong_Woods_006.jpg` | Blizzard gamescom 2025 Midnight reveal press kit, in-game screenshot | Full frame (×0.67). The spire stands in the right gap and the clouds fill the top. |
| `quelthalas-eversong-003` | Eversong Woods: blood-elf building with orrery, golden trees | 3840×2160 JPG | same page → `.../WoW_Midnight_GamescomReveal_Eversong_Woods_003.jpg` | as above | Full frame. The main building sits under the parchment, so only its wings show. |
| `khazalgar-isle-of-dorn-concept` | Isle of Dorn (Khaz Algar): earthen stone halls, forge fires, Dornogal tower | 4884×2732 JPG | https://blizzard.gamespress.com/World-of-Warcraft-The-War-Within-Zones-Deep-Dive-Assets → `2024/07/100303-97489b75/WoW_The_War_Within_Concept_IsleofDorn.jpg` | Blizzard press kit, TWW zone concept | Centred (×0.53). The statue tower shows in the left gap and the forge halls on the right. |
| `pandaria-jade-forest-temple` | Jade Forest (Pandaria): Temple of the Jade Serpent, jade dragon statue, pink sky | 2560×1600 JPG | https://blizzard.gamespress.com/World-of-Warcraft-Mists-of-Pandaria-Classic-Launch → `2025/07/212223-6bc63805/WoW_Classic_-_MoP_Screenshot_-_Jade_Temple_in_Jade_Forest_landscape.jpeg` | Blizzard MoP Classic launch press kit, in-game screenshot | 2560×1440 at ×1.0, middle band. The temple shows in the left gap and the dragon in the right gap. Only 2560 wide. |
| `alliance-housing-village` | Alliance housing neighbourhood (Midnight player housing): Stormwind/Elwynn-style blue-roofed houses, cobbled road | 3840×2160 JPG | https://blizzard.gamespress.com/midnightreveal → `2025/08/190038-7c97648c/WoW_Midnight_GamescomReveal_Housing_038.jpg` | Blizzard gamescom 2025 press kit, in-game screenshot | Full frame. The houses sit far left, mostly under the sidebar. The road and fences are what remain. |
| `dragonisles-ohnahran-postcard` | Ohn'ahran Plains (Dragon Isles): painted green steppe, path, boulders | 5100×1917 JPG | https://blizzard.gamespress.com/World-of-Warcraft-Dragonflight-Launch → `2022/11/102150-15fb90bc/Ohn_ahran_Plains_Post_Card.jpg` | Blizzard Dragonflight launch press kit, zone "postcard" concept | Centre 3408×1917 (×0.75). Calm but generic. Little shows that says Warcraft. |
| `dragonisles-thaldraszus-postcard` | Thaldraszus (Dragon Isles): floating islands, turquoise terraces, waterfalls, drakes | 3300×1178 JPG | same page → `.../Thaldraszus_PostCard.jpg` | as above | Centre 2094×1178 upscaled ×1.22 (within the 1.25 limit), so slightly soft. Very saturated turquoise. |
| `dragonisles-waking-shores` | Waking Shores (Dragon Isles): red rock spires at dusk, pink sky | 3840×2160 JPG | https://blizzard.gamespress.com/World-of-Warcraft-Dragonflight-Reveal → `2022/04/140326-da35d19d/WoW_Dragonflight_Waking_Shores_005_4K_PNG_jpgcopy.jpg` | Blizzard Dragonflight reveal press kit, in-game 4K screenshot | Full frame. The spires sit mostly under the parchment. The file is heavily compressed (482 KB for 4K). |
| `dragonisles-continent-concept` | Dragon Isles continent, aerial concept painting | 3982×1594 JPG | https://blizzard.gamespress.com/World-of-Warcraft-Dragonflight-Reveal → `2022/04/140242-de4a3930/WoW_Dragonflight_Dragon_Isles_Continent_Concept.jpg` | Blizzard Dragonflight reveal press kit, concept art | Centre 2834×1594 (×0.90). Busy mountains in both side gaps, and it reads like a map. |
| `silvermoon-skybox` | Silvermoon City at night under the Void eye (Midnight) | 3840×2160 JPG | https://blizzard.gamespress.com/wowmidnightlaunch → `2025/09/270149-c687c573/WoW_Midnight_Alpha_SilvermoonSkybox_032.jpg` | Blizzard Midnight alpha press kit, in-game screenshot | Full frame. The eye, which is the whole subject, sits under the parchment, so only dark purple remains. |

Checked and dropped: the classic loading screens in `Gethe/wow-ui-textures` (`Glues/LOADINGSCREENS`). The wide ones,
such as `LoadScreenEasternKingdoms4wide`, are 2048×1024 character collages with the WoW logo in the middle. The rest
are 1024×1024 or smaller. The press kits' character wallpapers (20th Anniversary, Warcraft 30th, MoP Classic key art)
are posters, not vistas.

Measured on the 2560 crops (mean grey / mean HSL saturation): Hallowfall 41% / 20%, Eversong 006 57% / 70%,
Isle of Dorn 39% / 31%, Jade Forest 38% / 34%, Silvermoon 17% / 45%.

## Ranked top three

### 1. `khazalgar-hallowfall-concept` (ship this)
- **Mood:** quiet, painterly and slightly misty. It feels like a loading screen, which suits a calm working tool.
- **Reads as Azeroth:** timber Arathi architecture, an airship and a rope bridge. It is unmistakably Warcraft at a
  glance, even to people who don't know Hallowfall.
- **Visible gaps in the mock:** the best of the set. The house and stone stairs fill the right column below the card,
  the glowing light shaft and distant spires fill the strip between sidebar and parchment, and the bridge runs along
  the bottom on both sides of the action bar.
- **Colours:** muted teal-grey with warm wood and gold highlights (saturation 20%). It sits under gold-on-dark-stone
  frames without competing, and its gold light echoes the frame trim. Tan parchment stands out clearly against it.
- **Darkness:** mid (41%). It needs only a light treatment.
- **Treatment:** multiply by 0.78 and add a 35% radial vignette (centre clear, corners at 65%). Optionally desaturate
  by 10%. The highest resolution of the set (6715 px), so it stays sharp on 5K screens.

### 2. `quelthalas-eversong-006` (second choice)
- **Mood:** bright, warm and celebratory: golden autumn under a big sky.
- **Reads as Azeroth:** instantly Quel'Thalas, and the current expansion's showcase zone.
- **Visible gaps:** the blood-elf spire fills the right column and the clouds fill the top strip. The left gap shows
  trees and path.
- **Colours:** orange-gold trees match the gold UI trim, but the saturation (70%) is high, and the cream clouds sit
  close to the parchment tan in value.
- **Darkness:** the brightest of the set (57%). It needs real darkening, or the panels look pasted on.
- **Treatment:** multiply by 0.68, desaturate by 20%, and add a 40% radial vignette. At 0.62 it turns muddy (tested).

### 3. `khazalgar-isle-of-dorn-concept`
- **Mood:** sturdy and fiery: stone halls with forge light.
- **Reads as Azeroth:** dwarven/earthen stonework that echoes Ironforge. It is very Warcraft but less iconic than
  the first two.
- **Visible gaps:** the statue tower fills the left gap, the forge halls and fires fill the right, and sky fills the top.
- **Colours:** grey-blue stone and orange fire suit dark stone frames well. The risk is that the stone panels blend
  into the stone in the picture.
- **Darkness:** mid (39%).
- **Treatment:** multiply by 0.75 and add a 40% radial vignette.

Honourable mention: `pandaria-jade-forest-temple` frames the gaps well (temple left, dragon right), but it is only
2560 wide, and its pink-green palette fights the gold-and-tan interface.

## Delivered
- `assets/wallpaper/khazalgar-hallowfall-concept.jpg` (6715×3719 original) and `khazalgar-hallowfall-concept-2560.jpg`
- `assets/wallpaper/quelthalas-eversong-006.jpg` (3840×2160 original) and `quelthalas-eversong-006-2560.jpg`

The Hallowfall original is 19 MB. It is above T3's 16 MB image limit, so the theme must use a downscaled and
darkened derivative of it, not the original file.

## Vanilla versions

Four extra theme versions use one of Blizzard's official WoW Classic launch press stills (3840×2160) instead of the
Hallowfall still: `theme/wow-azeroth-thousand-needles`, `-westfall`, `-andorhal` and `-cthun` (`.json` with its
`.webp`), named "Azeroth: Thousand Needles" and so on. The stills are in `assets/wallpaper/vanilla/`. Each is an
ordinary build of `src/` at the same 3200×1800 with only the wallpaper and the name changed, made by
`tools/make-versions.mjs` from `src/versions.json`, whose treatment (darken 0.6, saturate 0.85, vignette 0.5) overrides
`src/art.json`'s: the stills are brighter and more saturated than Hallowfall.

"Azeroth: Imperial Chamber" (`theme/wow-azeroth-imperial-chamber`) uses the Lordaeron throne room screenshot from
warcraft.wiki.gg (File:Throneroom.jpg, 1920×1080, `assets/wallpaper/imperial-chamber-1920.jpg`), kept at its own size
rather than enlarged, and darkened less (0.8) since it is a dark picture already.

### The second set (4 December)

Simon picked 17 more vanilla scenes; each is a version like the four above, with its own treatment in
`src/versions.json` (the darkening is set per picture so that all land near the same mean brightness behind the panels;
the very saturated ones are toned down). Sources and sizes are in `assets/wallpaper/vanilla/new-candidates-2026-12-04.json`.

- **13 fan shots, 2560×1080 (21:9):** in-game WoW Classic screenshots by **teebling**, released free as ultrawide
  wallpapers, one per zone and city ([Warcraft Tavern](https://www.warcrafttavern.com/community/art-resources/ultrawide-wallpapers-each-zone-and-city/),
  Scarlet Monastery from [barrens.chat](https://barrens.chat/viewtopic.php?t=1146)). Each is centre-cropped to
  1920×1080 and built at that size, like Imperial Chamber, so it is softer than the 4K stills. The Barrens' crop sits a
  little left of centre (focus 0.35) to keep the watchtower.
- **3 Blizzard press stills, 3840×2160:** Tirisfal Glades, Orgrimmar Sunset and Durotar from the
  [WoW Forever launch press kit](https://blizzard.gamespress.com/WoW-Forever-Launch-Press-Kit) (updated lighting;
  Durotar has characters round a campfire in the middle), and Stranglethorn Vale from the
  [Season of Discovery Phase 2 launch kit](https://blizzard.gamespress.com/WoW-Classic-Season-of-Discovery-Phase-2-Launch).
- **Undercity Throne Room, 3840×2160:** from [Wallhaven](https://wallhaven.cc/w/zyy3oy) (uploader "Innkeeper"),
  origin unknown; it is perfectly mirror-symmetric, so it may have been edited. Simon chose it anyway.

| Version | File | Darken | Other |
| --- | --- | --- | --- |
| Scarlet Monastery | `scarlet-monastery-hall-2560.jpg` | 0.85 | vignette 0.35 (a very dark hall) |
| Silverpine Forest | `silverpine-forest-2560.jpg` | 0.8 | |
| Stormwind | `stormwind-2560.jpg` | 0.62 | |
| The Barrens | `the-barrens-2560.jpg` | 0.42 | focus 0.35 (the brightest: open sky) |
| Undercity | `undercity-2560.jpg` | 0.85 | vignette 0.4 |
| Undercity Throne Room | `undercity-throne-room-3840.jpg` | 0.85 | vignette 0.4 |
| Ashenvale | `ashenvale-2560.jpg` | 0.75 | |
| Duskwood | `duskwood-2560.jpg` | 0.85 | |
| Hillsbrad Foothills | `hillsbrad-foothills-2560.jpg` | 0.68 | |
| Ironforge | `ironforge-2560.jpg` | 0.85 | saturate 0.8, vignette 0.4 |
| Orgrimmar | `orgrimmar-2560.jpg` | 0.6 | saturate 0.8 |
| Redridge Mountains | `redridge-mountains-2560.jpg` | 0.7 | |
| Loch Modan | `loch-modan-2560.jpg` | 0.5 | |
| Tirisfal Glades | `tirisfal-glades-mist-3840.jpg` | 0.8 | |
| Orgrimmar Sunset | `orgrimmar-sunset-3840.png` | 0.52 | saturate 0.75 |
| Stranglethorn Vale | `stranglethorn-jungle-temple-3840.jpg` | 0.7 | saturate 0.8 |
| Durotar | `durotar-campfire-3840.jpg` | 0.6 | saturate 0.7 |

All theme files (the main one is "Azeroth: Hallowfall") carry a fixed `id` and `"collection": {"id": "wow-azeroth",
"label": "Azeroth"}`. The T3 nightly of 30 November shows themes that share a collection on one card, named by what
differs ("Hallowfall", "Westfall", ...), as it does Catppuccin. That works only for themes added under Add theme (JSON
only, so without the picture); a theme published with its picture (`t3 theme set`, the only way a picture gets in)
loses the collection on the way, so for now the five still show as five cards.

Andorhal and C'Thun were animated for a while, from 4K clips (Seedance 2.0 at 3840×2160): `tools/make-animated.mjs`,
`src/animated.json` and the clips are in git history (commit 797992b). Simon dropped them (1 December): all five versions
are stills again, and no clips are planned for Thousand Needles and Westfall.
