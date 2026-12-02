# Hooked titles and media

Source: Tuan Le, "A Masterclass On The Psychology Behind Addictive Storytelling" (X article, 2026-11-29,
https://x.com/tuanle/status/2127094045239566601). Practitioner advice from short-form video work, not a
platform rule. The five steps below (Stop, Stay, Feel, Finish, Send) are the article's, applied here to
**titles and first lines**; bullets tagged *(practitioner)* come from it. The rule order, the pay-off and
accuracy rule, the title step, the visual step (real visual, alt text, no generated stand-in) and the
checklist are this skill's own additions.

## Rule order

1. **This skill's own rules win:** field and character limits, store and platform rules (title formats,
   banned words, founder-voice bans), keyword rules, the brand, and the skill's copy and anti-slop rules.
2. **Then the pay-off and accuracy rule** (step 4 below).
3. **Then this playbook.** A hook that breaks rule 1 or 2 is cut, however catchy. Where this file's
   general sections and its *In this skill* section differ, *In this skill* wins.

## The five steps, for a title and its first line

1. **Stop: earn the first second.** *(practitioner)*
   - Borrow a format people already know (the article's: a challenge, a reaction, a question put to a
     stranger, "how much do you pay for rent?"; for titles also a list or a before/after) and put one
     thing in it they can't predict. A brand-new format confuses; a fully predictable one bores.
2. **Stay: open a gap, then orient.** *(practitioner)*
   - Lead with the reader's gain, surprise or a "that's me" moment, not the product. Once a line reads like
     an ad, people scroll past; name the product after the hook.
   - Open a curiosity gap (Loewenstein's information-gap theory): a surprising number, a concrete
     contrast, a "that's me" scene. Close it in the content, not in the title. Use a question only where
     this skill's own rules allow one (several ban rhetorical questions).
   - In the first line, or the first 2 seconds of a clip, the reader knows where they are, who is
     talking, what kind of thing this is and what to watch for.
   - Authority shortcut: one credential up front ("Thai chef", "Harvard student" in the article; for a
     product, "12 years in network security" or "a 47k-star repo"). This skill's condition: only when it
     is true, sourced and relevant.
3. **Feel: make it about them.** *(practitioner)*
   - Words a reader can picture: concrete nouns, numbers, scenes. If you can't picture the line,
     rewrite it.
   - Climb the why-ladder (means-end chain): feature, then benefit, then what the reader actually cares
     about (time, money, sleep, not being blocked). Title the deepest rung that is still true.
4. **Finish: pay off every promise.** This is what keeps a hook from being clickbait.
   - *(practitioner)* Chekhov's gun: everything the title or visual sets up, the content delivers. Cut
     every line that adds no new information; link beats with "but" or "therefore", not "and then".
   - Never promise what the content, the product facts or the app don't contain: no invented numbers, no
     fake urgency, no "you won't believe".
   - Accuracy beats hook. When the true version is less exciting, use the true version.
5. **Send: make it worth forwarding.** *(practitioner)*
   - People share what makes them look good (Berger's social currency): the sharer should come across
     as having great taste. Examples of ours: a useful number, a free thing, a sharp insight.
   - It can be retold in one sentence. If it can't, the title is unclear.
   - Strong emotion travels: humor and surprise in the article, high-energy emotions in Berger and
     Milkman's study. Prefer them over flat information, kept honest.

## The title step

For each title-like field this skill names (title, headline, caption, pitch, post opener):

1. Write **3 options** that each fit the field's limit and every rule-1 rule. Vary the shape, not just
   the words (for example a number-led line, a before/after, a "that's me" scene).
2. Run each option through the **checklist** below. Score an item that cannot apply to the field as
   `n/a` (item 6 when the field has no visual of its own, item 3 for a store name) and give the result
   over the items that apply (`5/6`). An option that fails item 5 (pay-off) is out: write a new one in
   its place, so 3 options always remain.
3. Choose the option with the most passes; on a tie, the one that states its promise most plainly.
   Output it in the field, and keep the **other 2 as alternatives** where *In this skill* says, each
   with its checklist result in a few words.

## The visual step

- **One real visual** per title or post: a screenshot of the real product, a demo clip, a before/after
  with real data, or a real number shown large. It reads in under a second at phone size. A logo on a
  gradient, stock art or a decorative illustration does not count: it shows nothing the reader can check.
- **Alt text** for every image the skill places or specifies: one or two plain sentences saying what
  the image shows and the point it makes ("The inbox with 3 AI draft replies ready to send"). Not
  "image of", not a keyword list, never a claim the image doesn't show. When you cannot open the image,
  write the alt text from what the user or the source says it shows, and list it as unverified where the
  skill reports uncertainty.
- **No real visual available:** name the one to capture (which screen, which state) where *In this
  skill* says. Never generate a fake screenshot, mock data or a stock image to fill it.

## Checklist

1. A familiar shape with one unpredictable element?
2. The reader's gain or surprise first, the product second?
3. A gap opened in the title and closed in the content?
4. Can a reader picture it? Is there a real number or a real noun?
5. Does the content pay off every promise, with nothing invented or exaggerated?
6. One real visual, readable in under a second at phone size, with alt text?
7. Can someone retell it in one sentence, and would sharing it make them look good?

## In this skill (product-launch)

- **Where the title step runs (Step 5):**
  - The copy-bank writer: `copy.tagline-60` (the Product Hunt tagline and every owned profile line) and
    `copy.headline-8w`.
  - The core-family writer: the X launch post (`x.post` in `x.md`), the first two lines of the LinkedIn
    post (the hook the feed shows before it truncates), and the email subject (`email-list.subject`).
- **How alternatives are written:** each alternative is its own field-marked block right after the chosen
  value, with the same limits and the id `<field id>.alt-1` and `<field id>.alt-2`
  (`<!-- field: copy.tagline-60.alt-1 max=60 -->`); LinkedIn alternatives replace only the post's first
  two lines (`linkedin.opening.alt-1`, max=200, `launch-kit.md` → *Own channels*; the chosen post's first
  two lines keep to the same 200 characters). Put one plain line under them,
  outside any fence:
  `Checklist: chosen 6/6; alt-1 5/6 (no real number); alt-2 5/6 (product first)` (item 6 is `n/a` for a
  line with no visual of its own). `check_kit.py` checks alternatives like any other field. Platform
  guides copy the chosen value, never an alternative.
- **Where it does not run:** founder-voice files (hacker-news, r/programming, awesome-list pull requests)
  get no wording and no options; their brief keeps the platform's title rules. Each `reddit.md` section
  keeps one title in that subreddit's required format, as a draft the founder rewrites. Directory fields
  are descriptions: the copy test applies to them, not the three options. The same goes for the
  secondary board and gallery copy (`copy.tagline-100`, `copy.pitch-80`, `copy.feature-1` to
  `copy.feature-3`): one value each, still under the copy test.
- **Rules that win here:** the Product Profile is the only source of facts (SKILL.md rule 4); no
  superlatives (copy rule 2 in `launch-kit.md`); the platform title rules in the family files (Show HN
  format, subreddit title formats, the Product Hunt tagline limit); no vote requests. The copy test
  (`launch-story.md` §2) covers checklist items 4 and 5: an option that fails it is out. The X checklist
  (`launch-story.md` §3) still applies to the chosen X post; the hook is its first line.
- **The launch visual:** `assets.md` names one visual for each post channel in the plan (the X post, the
  LinkedIn post, the first Product Hunt gallery image, the GitHub social preview): a screenshot or demo
  clip of something the Product Profile says exists today, with its alt text in the `alt text` column.
  When none exists yet, `have` reads `missing`, `action` names the screen and state to capture, and
  `alt text` holds the planned alt text for that capture. With the video track on, the brief's first 2
  seconds show the real result (the outcome on screen, a before/after) from a real capture, not a
  product intro or a logo, and open the story's question (the villain); every claim is also on screen as
  text.
- **Reviewer (Step 6, `launch-kit.md` check 10):** a chosen title or an alternative that promises what the
  Product Profile does not support is blocking; a launch visual that is decoration (a logo on a gradient,
  stock art, a mock screen) or has no alt text is blocking; a title field without its two alternatives or
  `Checklist:` line is minor.
