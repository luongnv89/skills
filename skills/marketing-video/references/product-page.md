# The product page comes first

Rules for any video that promotes a product with a public **product page**. The product page is the store listing (App Store, Google Play, Mac App Store, Chrome Web Store, a marketplace page) or, when there is no listing, the landing page. It is the product's own pitch, so the video follows it. *(this skill's adaptation, from the owner's review of a first run: "it does not stick with the product page")*

## Which page

- **A live store listing first,** then the landing page. Use a page for a platform that has shipped. A draft listing in the repo, or a page that says "coming soon", is not the product page.
- **Sources disagree** (the README says Android, the site says "coming soon"): the live, public page wins. Write the conflict in `product-facts.md` under `## Conflicts`, and keep the losing claim out of the video and the copy.

## Record the page order (Step 2)

In `product-facts.md`, add a `## Page order` section with each line's source:

1. the title and subtitle (or the landing page's headline and sub-headline);
2. the first paragraph of the description;
3. the screenshot captions, **in store order**, with the image file each one comes from;
4. the highlights or feature list, in the page's order.

**Check:** the section exists, it has every screenshot the page shows, and each line names its source.

## Pick the features from the page (Steps 3 and 4)

- **Features and order come from the page.** The video's features are the page's top features, in the page's order: the subtitle's promise first, then the screenshot order. README, changelog or docs may add detail to a feature the page shows; they never choose the features. Leading with a feature the page doesn't lead with needs the user's OK, recorded in `brief.md`.
- **The hook still follows `strategy.md`.** It is a viewer pain or question, never the product. It must be the pain behind the page's top promise.
- **The why ladder picks the hook and the story; the page picks the features.** In the five-beat arc, the page's features are the Climb and the Turn. Each one is a scene that raises the stakes, not a flat list.
- **Reuse the page's words.** On-screen text uses the page's own captions and phrases where they fit. They are tested marketing copy, and they keep the video and the page saying the same thing.

**Check (Step 4):** each feature scene names the page line it comes from, in `brief.md` or the storyboard's `beat`. The first feature scene is the page's first screenshot, or the subtitle's promise.

## Visuals from the page (Step 5)

- **Use the page's own screenshot set first.** Download the images from the live page, or render them from a source kit in the product's repo (for example `metadata/screenshots/<version>/<locale>/src/`). If you render from a kit, the result must match the live page. Crop to the in-app UI when the store caption would repeat your on-screen text.
- **How many:** most feature scenes show a real page screenshot. Use at least 5 different screens in a 30 s video, or every screen the page has if it has fewer than 5.
- **No label is needed** on the page's own screenshots: they are the product's published marketing images. Never read their sample numbers aloud, and never present them in the copy as a user's results.
- **The page shows no screenshots:** capture the real product as in `production.md` → Real product visuals, and say so in the brief.

## The bigger-phone layout

A store screenshot shrinks to unreadable inside the template's default `.phone`, which keeps the whole frame in the safe area. For screenshot-led scenes, the vertical template has `section.phone-hero`:

- the text block sits across the top of the safe area;
- the phone is large below it, and its lower part may run into the bottom band.

The bottom band is where platform buttons and captions sit, so the band may cover only the phone. Keep all text and the screen's key UI above y = 1240, and keep the phone clear of the right-side buttons below y = 840 (`platforms.md`).
