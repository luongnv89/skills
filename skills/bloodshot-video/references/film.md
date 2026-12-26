# Writing the film

Contents: [Structure](#structure) · [Kit helpers](#kit-helpers) · [2D and 3D together](#2d-and-3d-together) · [Sound](#sound) · [Syntax traps](#syntax-traps)

## Structure

A film is a pure function from time to a picture. Build meshes, pictures and sound once in `film_scene`; compute everything else from `t` in `draw`. Never keep state between frames: the verifier, the stills and the renderer visit times in any order.

`film.blood`, top to bottom:

1. `namespace bloodshot.@FILM@`.
2. Constants: copy, `T_` times in ms, brand colours, the layout block.
3. `struct Film`: the ids of meshes and pictures, and measured type.
4. Per shot: pose functions of `t`, a `shot_…` that fills `stage.scene3d`, and a `scene_…` that adds 2D.
5. `draw`: chooses the scene by time. `deep` must be true exactly while a traced scene is on screen.
6. `music`, `soundtrack`, `film_scene`, `main`.

**Add a shot:** add its `T_` constant; write `scene_x`; add a branch in `draw`; include it in `deep` if traced; add its start to `cuts`; add a `seq` beat; add it to `shots` in `film.json`.

**Remove the card shot** (a one-shot film, such as a logo reveal): delete `shot_card`, `scene_card`, `card_pose`, `card_rect`, the `card…` fields of `Film` and their lines in the rig, `T_FLAT`, `T_HERO`'s `seq` beats, `CARD…` and `assets/card.png`. Use `images: []` and `cuts: []`, set `deep` to true, draw the hook in `scene_hero`, and leave one shot in `film.json`.

**Change the length:** `T_STOP`, the bars in `music`, and `duration_ms` in `film.json`.

**Move the hit:** change `T_HIT`, then its cue in `film.json`, then the notes that ring with it. At 120 BPM a bar is 2000 ms and a step 125 ms: bar = `T_HIT / 2000 + 1`, step = `(T_HIT % 2000) / 125`. The template's 4500 is bar 3, step 4, which is why its bar-3 pattern starts with four dots. For 3000 (bar 2, step 8) write `"........1.3.5..."` in bar 2 and end the busy patterns in bar 1. Keep the steps just before the hit empty.

**Times that follow others in the template:** the block leaves at `T_HERO + 300` (in `block_pose` and in `shot_hero`), the camera arrives 1700 ms after `T_HERO`, the whooshes last 900 and 600 ms, and the card is square on at `T_FLAT - 250`. Keep about 1500 ms from `T_HERO` to `T_HIT`, or change these too.

**Change the background:** set `BG`, then get the matching `VOID` with `bsv engine measure solve-color '#0a0a0a' --grade none --json`. If they differ, a seam shows between traced and flat shots.

## Kit helpers

All are in `kit3d.blood`. Units: 1 world unit = 100 canvas points, z = 0 is the picture plane, +z is toward the camera.

| Job | Helper |
|---|---|
| An arrival | `snap`, or `eased` for something heavy |
| A camera or big move | `eased`, `whip` (fast middle) |
| A bar or mask that wipes | `wipe` |
| Opacity only, never position | `fade` |
| Canvas point to world | `wx(x)`, `wy(y)` |
| Camera about a point | `orbit(target, yaw, pitch, zoom, 0.0)`, in radians |
| Rounded slab for a screen | `slab(w, h, r, deep)` with `face(.Round {…}, 0.0, 0.0, w, h)` for the picture |
| Plate with a slot | `socket(plate, slot, deep)`, sized by `place(k)` |
| Closed slab in one material | `tile(w, h, r, deep)`. A bare `slab` has an open front |
| Any beveled solid | `solid(loops, cy, scale)` |
| Things that land | `land` (tumble, wait, drop), `struck` (the recoil) |
| Round part | `disc(r)`, made for a round slot in `socket` |
| Surfaces | `screen(map)`, `shell_mat()`, `plastic(rgb)`, `vivid(lit, shown)` for a brand colour on a curved part |
| Light | `lights(card, scene, at, power)` |
| Trace settings | `trace_screen()` when a readable picture is in shot, `trace()` for glossy solids |
| Headline | `headline(…, at_ms, out_ms, t)`. Pass `t + bloodshot.ms(1500)` to have it settled on frame 0; `out_ms` shifts too, so to leave at 1250 pass 2750 |
| Exact colour on a square face | `paint_face` |
| Flat twin of a card | `flat_card` |
| Terminal | `terminal`, `type_line`, `mono` |
| Push-in on a picture | `Framing`, `focus` |

The project owns its copy of the kit, so change it freely.

## 2D and 3D together

- **Order:** 2D draws over the traced scene. Nothing 2D can go behind a 3D object.
- **Shutter:** call `s.begin_shutter(cam(t), cam(shut), trace())` first, with `shut = shutter_end(stage, t)`. Give every moving thing its pose at both times through `moving_instance`. A thing given only one pose does not blur.
- **Unfilled root:** while `deep` is true the root has no background and `stage.plate_ground_full(BG)` tells the contrast check what is behind the text.
- **Handover to a twin:** finish the 3D move about 250 ms before the cut, fade the twin in over 200 ms, then cut to a `flat` shot. Traced screens show strong blue, cyan, orange and green paler than they are; the fade softens the change, but a large saturated area still visibly shifts. Keep big areas of a card muted, or make the card square on early.
- **Brand colour in a traced shot:** the display transform mutes saturated colours. On a flat square face, put `paint_face` over it. On a round or curved part, use `vivid`. It ignores camera roll and does not go behind objects in front of the face.

## Sound

The film synthesizes its own sound; there is nothing to license.

- `audio.Score`: patterns of 16 steps per bar. In note strings, digits are scale degrees and `~` holds; the second string is loudness, 0 to 9. Arguments are first bar and last bar, counted from 1.
- `mix.foley` places effects by time: `whoosh` under a move, `stamp_thunk` for a soft landing, `add_cinema_impact` with `lock_hit` for the one big hit, `key_tick` for typing, `modal_pop`, `tab_switch` and `verify_chime` for interface moments.
- Keep the biggest impact for one or two moments.
- `mix.bounce_report()` masters the mix, at about −16.5 LUFS with the template's settings. Don't add a second limiter.
- Let the music breathe out: `fade_tail` on the bounced music, over the last 1 to 1.5 s. `Score.tail_fade` has no effect before `bounce_raw`.

## Syntax traps

| Symptom | Cause |
|---|---|
| Unknown name or bad interpolation in a string | `$` starts interpolation. Write `$$` for a dollar sign, `"$i"` or `"${expr}"` for a value |
| Type mismatch on a list of whole numbers | Type the first item: `[0u64, 500, 1000]` |
| Type mismatch on a number | `f32` needs a decimal point (`1.0`), `u32` a suffix (`1u32`). Convert with `i.to_f32()` |
| A negative number after an operator | Write `0.0 - x` or `x * -1.0` |
| Unknown type `audio.AudioBuffer` | It is `audio.Buffer` |
| Missing effect in a `needs` list | A function that loads pictures needs `bloodshot.Host`; the scene also needs `std.sys.Fs, bloodshot.TextHost` |
| Two panels with one key | Every panel, text and layer key must be unique within a frame |
| A masked headline is missing | Give it its own layer, as `headline` does |
| Text overlaps after a monospace run | `exact_advance` reads 2.5% narrow for `FACE_MONO`; use `MONO_W` |

For anything else: `bsv engine catalog "<name>" --limit 5 --json`, then read the source line it gives. Films that ship with the engine are good examples: `src/examples/flagship/copper_relay.blood` (2D with sound) and `celadon.blood` (3D).
