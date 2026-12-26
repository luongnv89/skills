# Recipes

Every code block here was compiled, passed the verifier and was rendered with the kit. Blocks use the starter film's names (`CX`, `CH`, `INK`, `ACCENT`, `r.light`).

Contents: [Logo as an object](#logo-as-an-object) · [A badge out of the dark](#a-badge-out-of-the-dark) · [A set that lands in order](#a-set-that-lands-in-order) · [A phone that spins](#a-phone-that-spins) · [Terminal](#terminal) · [Push-in](#push-in-on-a-screen) · [Materials](#materials) · [Light](#light) · [Camera](#camera) · [Liquid](#liquid)

## Logo as an object

`solid` sweeps an `Outline` through a bevel profile. An outline is a signed distance: negative inside. The kit has `.Round` (circle to rounded rectangle) and `.Cut` (square with cut corners; an octagon when `cut` is about 1.41 × `r`).

1. Draw the mark on a 64-unit grid centred on (0, 0), y up.
2. Split it into parts that each contain their own centre and have no part hidden behind another as seen from that centre. A ring, a keyhole and an arrow head work; an S or a letter with a hole does not, so split it into several solids.
3. Add one `Outline` case per shape, in `enum Outline`, `Outline.d` and `Outline.reach`.
4. Build plates with `socket`, or call `solid` with loops ordered from the centre of the front, outward, and round the back.

A bevel 1.5 to 2 grid units wide catches the light; sharp edges vanish on a dark ground. The first loop must shrink to almost nothing (`off: reach * -0.9995`), or the face has a hole.

For lettering or a logo too complex to split, keep it flat: put it on a slab as a picture with `face` and `screen`.

## A badge out of the dark

A dark object on a cut appears as a black silhouette. Raise the light over about 700 ms.

```blood
priv fn shot_badge(r: Film, mut s: bloodshot.Scene3D, t: u64, shut: u64) {
    let c = p3(wx(CX), wy(CH * 0.5), 0.0)
    // Comes out of the dark, so it never pops in as a black silhouette.
    let up = 0.05 + 0.95 * eased(t, T_BADGE, 700)
    s.begin_shutter(badge_cam(c, t), badge_cam(c, shut), trace())
    lights(r.light, mut s, c, up)
    s.instance(r.badge, bloodshot.Transform3D.at(c).compose(place(0.06)), shell_mat())
}
priv fn badge_cam(c: bloodshot.V3, t: u64) -> bloodshot.Camera3D {
    let u = bloodshot.ramp(t, bloodshot.ms(T_BADGE), bloodshot.ms(2000))
    orbit(c.mul(0.0), -0.5 + 0.7 * u * (2.0 - u), 0.12, 1.0, 0.0)
}
```

Mesh: `g.add(socket(.Cut { r: 28.0, cut: 40.0, s: 1.6 }, .Round { w: 12.2, h: 12.2, r: 12.2, cy: 0.0 }, 9.0))`. `r` equal to `w` and `h` makes the slot round. `disc(11.0)` fits it.

**Seat a part:** a slot is 5 grid units deep. A part whose back is at depth −b rests on the floor at `home` z = (b − 5) × k: b is 3.3 for the template's block and for `disc`, which gives −1.7 × k.

## A set that lands in order

For sorting, stacking, collecting or scheduling. Give the set one accent, and one sound per landing (`mix.foley.stamp_thunk`).

```blood
priv const CARDS: u64 = 5
/// Card i of a set: scattered at first, then each drops into its place in a row, one every 250 ms.
priv fn card_at(i: u64, t: u64) -> bloodshot.Transform3D {
    let x = (i.to_f32() - 2.0) * 1.25
    let hit = T_SET + 900 + 250 * i
    let mess = p3(1.5 * (hash(i, 3) - 0.5) + x * 0.6, 0.5 + 0.8 * hash(i, 5), 0.4 + 0.35 * i.to_f32())
    let u = eased(t, hit - 420, 420)
    let at = mess.add(p3(x, -0.7, 0.0).sub(mess).mul(u))
    bloodshot.Transform3D.at(at.add(p3(0.0, 0.0, -0.08 * knock(t, hit)))).rotated_about(p3(0.3, 0.2, 1.0), (1.0 - u) * (1.4 * hash(i, 7) - 0.7))
}
priv fn shot_set(r: Film, mut s: bloodshot.Scene3D, t: u64, shut: u64) {
    let u = bloodshot.ramp(t, bloodshot.ms(T_SET), bloodshot.ms(2500))
    let v = bloodshot.ramp(shut, bloodshot.ms(T_SET), bloodshot.ms(2500))
    s.begin_shutter(orbit(p3(0.0, 0.0, 0.0), mix(-0.35, 0.1, u), 0.16, 1.0, 0.0), orbit(p3(0.0, 0.0, 0.0), mix(-0.35, 0.1, v), 0.16, 1.0, 0.0), trace())
    lights(r.light, mut s, p3(0.0, 0.0, 0.0), 1.3)
    for i in 0..CARDS {
        let one = i == 2
        s.moving_instance(r.sheet, card_at(i, t), card_at(i, shut), if one { plastic(ACCENT_LIT) } else { plastic(p3(0.16, 0.17, 0.2)) })
    }
}
```

Mesh: `g.add(tile(1.0, 1.3, 0.09, 0.1))`. Give each scattered part its own depth, as the last term of `mess` does, so parts don't cut through each other.

## A phone that spins

```blood
priv const PW: f32 = 2.66
priv const PH: f32 = 5.595
/// Rises, holds at an angle, then makes one full turn and stops square on.
priv fn phone_spin(t: u64) -> f32 { std.f32.TAU * whip(t, T_SPIN - 380, 760) }
priv fn phone_pose(t: u64) -> bloodshot.Transform3D {
    let u = 1.0 - eased(t, 0, 1300)
    let w = 1.0 - eased(t, T_SPIN - 250, 850)
    bloodshot.Transform3D.at(p3(wx(CX), wy(CH * 0.5) - 0.9 * u, -0.4 * u)).yaw((-0.75 * u - 0.24) * w + phone_spin(t)).pitch(0.05 * w)
}
priv fn shot_phone(r: Film, mut s: bloodshot.Scene3D, t: u64, shut: u64) {
    let cam = orbit(p3(0.0, 0.0, 0.0), 0.0, 0.0, 0.88, 0.0)
    let turning = phone_spin(t) > 0.03 && phone_spin(t) < 6.25
    s.begin_shutter(cam, cam, if turning { trace() } else { trace_screen() })
    lights(r.light, mut s, p3(wx(CX), 0.0, 0.0), 1.0)
    s.moving_instance(r.phone, phone_pose(t), phone_pose(shut), shell_mat())
    // The picture changes while the back faces the camera.
    let map = if phone_spin(t) > std.f32.PI { r.screen_b } else { r.screen_a }
    s.moving_instance(r.phone_face, phone_pose(t), phone_pose(shut), screen(map))
}
```

In the rig, with pictures of 532 × 1119 px or the same shape:

```blood
phone: g.add(slab(PW, PH, 0.4, 0.27))
phone_face: g.add(face(.Round { w: PW * 0.5, h: PH * 0.5, r: 0.4, cy: 0.0 }, -0.012, 0.0, PW, PH))
screen_a: load(mut g, "target/@FILM@_assets/phone-a.png")?
screen_b: load(mut g, "target/@FILM@_assets/phone-b.png")?
```

Don't add a real maker's logo or an exact copy of a device. A plain rounded slab reads as a phone.

## Terminal

```blood
priv fn scene_term(t: u64, mut stage: bloodshot.Stage, mut v: ui.View<bloodshot.PreviewMsg>) {
    terminal(mut v, ui.Rect.new(CX - 380.0, 150.0, 760.0, 170.0), 1.0)
    type_line(mut v, mut stage, "cmd", "$$ acme deploy --prod", CX - 354.0, 196.0, 19.0, INK, T_TERM + 200, 1100, t)
    mono(mut v, mut stage, "out", "Deployed in 4 s", CX - 354.0, 232.0, 19.0, ACCENT, fade(t, T_TERM + 1500, 90))
}
```

On a vertical canvas use `ui.Rect.new(44.0, 330.0, 452.0, 200.0)` with text at x 62: 35 characters fit on a line at 19 pt.

## Push-in on a screen

Sizes inside `Framing` and `focus` are points of the picture as first drawn, not pixels.

```blood
priv fn scene_push(t: u64, mut stage: bloodshot.Stage, mut v: ui.View<bloodshot.PreviewMsg>) {
    // The picture is 1600 x 900 px, drawn as 800 x 450 points.
    let view = ui.Rect.new(CX - 400.0, 60.0, 800.0, 420.0)
    let wide = Framing { x: 0.0, y: 0.0, s: 1.0 }
    let near = Framing { x: 190.0, y: 60.0, s: 1.6 }
    let c = wide.to(near, whip(t, T_PUSH + 300, 700))
    stage.image_clipped(CARD, c.map(view, ui.Rect.new(0.0, 0.0, 800.0, 450.0)), view, 1.0, false)
    focus(mut v, mut stage, "ring", c.map(view, ui.Rect.new(206.0, 71.0, 248.0, 168.0)), INK, fade(t, T_PUSH + 1100, 140))
}
```

The clip rectangle must be smaller than the canvas, or the verifier reports a clip.

## Materials

| Surface | Material3D |
|---|---|
| Printed screen | `screen(map)`: shows the picture's own colours whatever the light does |
| Dark coated metal | `shell_mat()` |
| Coloured plastic | `plastic(p3(r, g, b))`, linear values |
| Brand colour on a curved part | `vivid(lit, shown)`: linear albedo, then the display colour. Yellow: `vivid(p3(0.98, 0.69, 0.006), p3(1.0, 0.86, 0.0))` |
| Porcelain, ivory | `albedo: p3(0.86, 0.86, 0.84), roughness: 0.35, clearcoat: 0.7, coat_roughness: 0.1` |
| Liquid | `liquid_mat()` |

Albedo is linear: sRGB 128 is about 0.21. Saturated colours look duller than the number suggests.

The engine ships more recipes, including glass, cloth and brushed metal: see its `materials.md`.

## Light

`lights` gives a tall soft key from the left, a cool rim strip on the right, a bar above, and a dim wall behind the camera that gives flat metal something to reflect. Change `power` first. A dark object on a dark ground is drawn by its rim and top lights; move those before adding more.

For a hit, use a `point_light` near the contact with `bloodshot.flash`, as `shot_hero` does. Stay under 3 flashes in any second.

## Camera

- One move per shot, slow after the hit. `orbit` angles of 0.1 to 0.6 radians are plenty.
- Zoom 1 keeps the picture plane at canvas scale, so 2D copy still lines up.
- Never roll a camera that `paint_face` uses.
- Keep the object's final position clear of the copy: stills at the end of the shot show it.

## Liquid

Start with `bsv new … --template liquid`: runs on a card, a pool in a slot, drips, and a burst on the hit.

`Flow` describes runs on a flat face, in world units and film seconds:

| Field | Meaning |
|---|---|
| `x0 x1 y0 y1` | the wetted area. Leave 0.1 to 0.2 beyond the outer runs, but never past the plate's edge |
| `nx ny` | grid. About 65 to 100 points per unit; more costs CPU time |
| `runs` | up to 16 |
| `sx half sy` | the source row: centre, half width, height |
| `edge` | the y where drops leave the face |
| `size speed` | thickness of a run, and how fast it slides |
| `from_s spread_s shut_s` | first run, spread of the starts, and when the source shuts (99 for never) |
| `pool` | half size of a square pool, or 0 for beads |
| `cap bend` | roundness, and the y where the plate's chamfer begins (−99 for none) |

- Change the colour with `LIQUID`. Ink `(0.01, 0.012, 0.03)`, blood `(0.30, 0.0035, 0.006)`, water needs a different material (see the engine's `liquid.md`).
- Shut the flow about 40 ms before a block lands, or the pool pokes through it.
- `burst(scene, tear, at, ring, drops, hit_ms, t, shut)` throws drops from a ring, then hangs them in slow motion. 210 drops is a lot; try 80 first.
- Sound: `drip` per falling drop, `splat` on the hit.
- Liquid shots stay `3d` to the end: a flat twin would hide the liquid.
- The verifier takes much longer on these films (about 45 s against under 1 s), because it moves every vertex.
