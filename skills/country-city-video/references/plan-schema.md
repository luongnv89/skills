# plan.json schema

`plan.json` lives in the work dir. `ccvideo` reads it on every command and writes `pick`, `credit` and `music_credits` back into it.

## Top level

| Field | Required | Meaning |
|---|---|---|
| `place` | yes | Display name, used in CREDITS.txt |
| `size` | no | `WIDTHxHEIGHT`, default `1920x1080`; `1080x1920` for vertical. Text and layout scale with the height |
| `fps` | no | Default 30 |
| `length` | no | Target seconds (default: the sum of `timing`, about 20). Every slide duration is scaled to hit it |
| `timing` | no | Seconds: `hero` 1.6, `start` 0.85 (first scene), `end` 0.38 (last scene), `closer` 1.1, `final` 2.6. Scenes ramp linearly from `start` to `end` |
| `fonts` | no | `{"title": "/path/serif.ttf", "subtitle": "/path/condensed.ttf"}` to override the automatic choice (Didot / DIN Condensed on macOS) |
| `slides` | yes | At least 5; see below |

## Slide

| Field | Default | Values and meaning |
|---|---|---|
| `role` | `scene` | `hero` (first, big title), `scene`, `closer` ("this is"), `final` (last, big title) |
| `title` | required | Local-language name, with correct diacritics |
| `subtitle` | `""` | English name in capitals |
| `source` | `commons` | `commons`, `ai` or `file` |
| `query` | — | Commons search text (required for `commons` until picked) |
| `file` | — | Image path for `ai` and `file` slides; relative paths resolve against the work dir |
| `credit` | — | `{"work","author","license","url"}`; written by `pick`, required for `ai`/`file` |
| `pick` | — | Written by `pick`; never edit by hand. Keep slide order fixed after `search`: candidates and images are stored by slide number |
| `layout` | `band` | `band` (sky band), `full` (full-bleed with the title over the photo; use when the top of the image is empty sky or night), `fit` (whole photo scaled and feathered into near-black; for tall night subjects in the final) |
| `gravity` | `north` | Which part of the photo survives the crop: `north`, `center`, `south` |
| `text` | `auto` | `auto` picks from the band's luminance; `dark` or `light` forces it |

## Example (abridged)

```json
{
  "place": "France",
  "size": "1920x1080",
  "slides": [
    {"role": "hero", "title": "France", "subtitle": "FRANCE", "query": "Mont-Saint-Michel sunrise"},
    {"title": "Tour Eiffel", "subtitle": "EIFFEL TOWER", "query": "Eiffel Tower Trocadéro"},
    {"title": "Croissant", "subtitle": "CROISSANT", "query": "croissant"},
    {"role": "closer", "title": "Voici", "subtitle": "THIS IS", "query": "Seine Paris night", "layout": "full"},
    {"role": "final", "title": "France", "subtitle": "FRANCE", "query": "Eiffel Tower night illuminated", "layout": "fit"}
  ]
}
```
