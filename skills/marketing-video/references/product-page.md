# The product page comes first

Rules for **launch** and **promo** videos of a product with a public **product page**. *(this skill's adaptation, from the owner's review of a first run: "it does not stick with the product page")*

- **Release:** the changelog picks the one change. The page supplies wording and visuals only when it shows that change.
- **Evergreen:** the page applies only to the product mention.

## Which page

- **Order of preference:** a live store listing first (App Store, Google Play, Mac App Store, Chrome Web Store, a marketplace page), then the landing page. A GitHub README is the landing page only when the product has neither.
- **Never the product page:** a draft listing in the repo, or a page for a platform marked "coming soon". One exception: when no live page can be reached, the repo's store text for the current version stands in, marked (`repo-context.md` → Reading order).
- **Language:** use the listing in the video's language. When there is none, translate the page's lines and mark each `(translated from <locale>)` in `## Page order`.
- **Inside the product's repo:** a page source file or a store folder there helps read the live page; when the live page is reachable, it never overrides it.
- **Sources disagree** (the README says Android, the site says "coming soon"): the live public page wins. Write the conflict under `## Conflicts` in `product-facts.md`, and keep the losing claim out of the video and the copy.

## Record the page order (Step 2)

In `product-facts.md`, add a `## Page order` section, each line with its source:

1. the title and subtitle, or the landing page's headline and sub-headline;
2. the first paragraph of the description;
3. the screenshot captions **in store order**, each with the image file it comes from;
4. the highlights or feature list, in the page's order.

**Skip** any line or screenshot whose message is a price, rating, user count, testimonial, award or press logo, unless the user confirms it (SKILL.md rule 3). Mark it `skipped (rule 3)`. The features start at the first remaining line.

**Check:** the section exists, lists every page screenshot with its file (skipped ones marked), and names a source on each line.

## Pick the features from the page (Steps 3 and 4)

- **Features and order come from the page.** The video's features are the page's top features, in the page's order: the subtitle's promise first, then the screenshot order. README, changelog or docs add detail to a feature the page shows; they don't choose the features. Leading with a feature the page doesn't lead with needs the user's OK, recorded in `brief.md`.
- **Placement in the five beats** (the same placement as in `strategy.md`):
  - The Before, Break and Climb stay on the viewer's problem, with no product.
  - The product enters at the **Turn** with the page's first feature.
  - The next page features follow as the payoff, one scene each, each answering the hook's pain. Label each scene's `beat` as `payoff: <page line>`.
  - The Land ends on the new normal, then the end card, never a feature list.
- **The hook still follows `strategy.md`.** It is a viewer pain or question, never the product: the pain behind the page's top promise.
- **Reuse the page's words.** On-screen text uses the page's own captions and phrases where they fit: tested copy that keeps the video and the page saying the same thing. Keep each scene's text to a kicker plus one `.mid` of at most 3 rendered lines; in `phone-hero` that is about 20 characters a line at 62 px (separate one-line blocks add spacing and touch the phone). Shorten a long store sentence to its key phrase rather than shrinking the font, and check on the contact sheet that no line hides behind the phone.

**Check (Step 4):** each feature scene names the page line it comes from, in `brief.md` or the storyboard's `beat`, in page order.

## Visuals from the page (Step 5)

- **Get the page's own screenshot set.** Download the images from the live page, or render them from a source kit in the product's repo (for example `metadata/screenshots/<version>/<locale>/src/`). A rendered kit must match the live page.
- **Crop baked-in captions.** When a store image carries its own caption, crop to the in-app UI, for example `ffmpeg -i store-1.png -vf crop=W:H:X:Y screen-1.png`. Check the crop on the contact sheet.
- **How many:** use every page screen once, up to the number of feature scenes. Never show the same screen in two scenes. If there are more feature scenes than page screens, use real captures (`production.md` → Real product visuals) for the rest.
- **No label is needed** on the page's own screenshots: they are the product's published marketing images. Never read their sample numbers aloud, and never present them in the copy as a user's results.
- **No page screenshots** (a text-only landing page): capture the real product as in `production.md`, and say so in the brief.

## The phone-hero layout

A store screenshot shrinks to unreadable inside the template's default `.phone`, which keeps the whole frame in the safe area. For a **portrait phone screenshot**, use `section.phone-hero`:

- the text block sits across the top of the safe area;
- the phone is large below it, from y = 560, and its lower part runs into the bottom band.

Desktop or landscape screens go in `.shot`, never in `phone-hero`.

**Captions** sit at y ≈ 1090–1240, over the middle of the phone. The owner accepted this: muted viewers need them. So the screen's key UI must sit between y = 560 and y = 1090, the top ≈ 40% of the screenshot. Pick or crop screens whose key UI is at the top, and check it on the contact sheet. The phone stays clear of the right-side buttons below y = 840 (`platforms.md`).
