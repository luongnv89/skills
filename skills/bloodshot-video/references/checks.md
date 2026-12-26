# Checks, fixes and speed

## Verifier findings

`bsv verify` prints the counts and the `first` defect with its frame and rule. The counts group the rules (`motion`, `pad`, `clip`…); look up the rule. See what is drawn there with `bsv film <project> --dump-layout f<frame> --json` and `bsv stills <project> --at <frame>`.

| Finding | Usual cause | Fix |
|---|---|---|
| `pop-in`, `pop-out`, `fade-cut` | something appears at full strength | `fade` over 80 to 160 ms, or add the time to `cuts` when the whole picture changes |
| `jump`, `teleport`, `snap` | something moved too far in one frame | lengthen the move, or give the new thing its own key; at a real cut, add the time to `cuts` |
| `jiggle`, `oscillation`, `text_subpixel_jiggle` | a value rings or text trembles | use an ease without overshoot, or move text inside a layer |
| `duplicate` | two things share a key in one frame | make the key unique, e.g. `"dot$i"` |
| `non-finite` | a division by zero or a root of a negative number | guard the value with `fmax` |
| background change | the root colour switched | add the time to `cuts` |
| `blur_strobe_risk`, `blur_snap_ghost` | a fast flat move shows separate copies | lengthen it, use `wipe` or `whip`, keep the shot `flat` (16 samples) |
| `clip_violation`, `outside`, `cut` | something leaves the canvas or its clip box | move it, or use `image_clipped` with a clip smaller than the canvas |
| `contrast_low` | text under 4.5:1 | lighten or darken the text colour |
| `overlap`, `sibling_overlap`, `crowded`, `text_overflow` | copy collides or runs out of its box | shorten the copy first, then the size |
| `dropped_shapes`, `gpu_cap_exceeded` | too many shapes in one frame | draw fewer, or use one picture |
| `audio_gate` | the mix clips, clicks or is off level | lower the loudest `foley` call |

Never silence a finding by moving it off frame or hiding it from the verifier.

## Look at the picture

The verifier can't see. Open `out/stills.jpg` and answer for each tile:

1. Frame 0: is the hook readable, with no motion needed?
2. Both sides of every cut: does anything jump that should not? Compare a card with its flat twin: corners, size, colour.
3. Each shot's middle: is there one thing to look at?
4. Around each cue: do the parts touch, without passing through each other?
5. Is any object cropped by accident, a black silhouette, or showing a hole?
6. Vertical: is all copy inside the safe area?
7. Is any screen stretched, blurred, or showing something private?

Then use `bsv stills <project> --at <frame> --full` on the 3 most important frames, open the PNGs in `out/stills-at/`, and check small text and edges. Judge banding and dark detail there too: a viewer may compress a sheet.

## Judge lines in `bsv check`

- `picture …`: still or dark stretches, by frame. Fine for a held card or a dark opening; otherwise something failed to draw.
- `edge_chop`: the line says which end. The start is normal when music begins at full level on frame 0. The end means the sound is cut off: start `fade_tail` earlier, and keep effects clear of the last second.
- `hf_floor`: high frequencies jump in a quiet passage. Whooshes, and music fading to silence, set it off. Compare its times in `check.json` (`qa.audio.hf_floor_steps`) with your effects. If they match, say it is intended; if not, find the sound.
- `cue`: over 100 ms fails. It becomes `judge` when the picture hardly changes at that moment, as in the starter film: look at the frames before and after the hit, and make the contact more visible if you can't see it. No value means no clear sound was found near the cue: make the hit sharper or remove the cue.
- `listening`: always there. Ask the user.

A pass on flash safety means no violation of the WCAG 2.3.1 limits was measured. It is not medical advice.

## Make it faster

Run `bsv estimate` and change the slowest shot first. On an M1 Max the starter film's traced shots took about 0.2 s per frame and its flat shot 0.04 s. Film-length examples: 33 s with half of it traced and heavy liquid took about 16 min; a flat 33 s film about 90 s.

1. Mark reading shots `flat`, and split a shot where the twin takes over.
2. Lower `spp` in `trace()`. Denoised glossy solids look finished at 16; screens use up to 32 with adaptive sampling and no denoising, which would soften text.
3. Use 2 bounces when nothing reflects another object.
4. Reduce `nx`, `ny`, `runs` and drops in liquid shots.
5. Compute shared values once per frame, not once per vertex, as `Flow.at` does.

Don't trade away 1080p or the frame rate without asking.

## Delivery

- The MP4 is H.264 + AAC at 60 fps. Limits change: check the platform's current help page. If an upload is refused for its frame rate, make a copy: `ffmpeg -i film.mp4 -r 30 -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a copy film-30.mp4`.
- Say which files hold which format, and that nothing was posted.
