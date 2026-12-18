# AI branch: generating the images

Use this branch only when an image-generation tool is available in the session (an MCP image tool, or a CLI or API the user has configured). Rule 4 in SKILL.md applies: if each image is billed, state the count (one per slide) and ask once before generating.

## Prompt template (one per slide)

> Cinematic editorial photograph of <subject>, <place>, <time of day / light>. The subject sits in the lower 55% of the frame, centred. The upper 45% is a clean, smooth gradient background (<sky colour or plain studio colour>) with nothing in it. <landscape 16:9 | vertical 9:16, matching plan.size>, ultra detailed, high-end travel campaign. No text, no letters, no watermark, no border.

- Vary the light and backdrop colour across slides (golden hour, blue hour, pastel studio colours for food) so the cuts feel varied, like a curated campaign.
- Food and objects: a close-up on a plain coloured backdrop.
- Night closer and final: a dark sky in the upper part.

## After generating

1. Save each image as `<work dir>/ai/NN.png` (NN = slide number, two digits).
2. On each slide set `"source": "ai"`, `"file": "ai/NN.png"` (relative paths resolve against the work dir), `"layout": "full"` (the prompt already reserved the empty top), and `"credit": {"work": "<subject>", "author": "AI-generated with <tool/model>", "license": "AI-generated", "url": ""}`.
3. Look at each image before `fetch`: regenerate one that shows text, a wrong landmark or warped architecture (max 2 retries per slide, then switch that slide to Commons).

Mixed runs are fine: a slide whose generation fails can use `source: "commons"` with a `query`.
