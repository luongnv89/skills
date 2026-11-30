# Hooked titles and media

Source: Tuan Le, "A Masterclass On The Psychology Behind Addictive Storytelling" (X article, 2026-11-29,
https://x.com/tuanle/status/2127094045239566601). Practitioner advice from short-form video work, not a
platform rule; this file applies its five steps (Stop, Stay, Feel, Finish, Send) to **titles, first lines
and the image or clip that goes with them**. The rule order, the pay-off and accuracy rule, and the
three-options step are this skill's own additions.

## Rule order

1. **This skill's own rules win:** field and character limits, store and platform rules (title formats,
   banned words, founder-voice bans), keyword rules, the brand, and the skill's copy and anti-slop rules.
2. **Then the pay-off and accuracy rule** (step 4 below).
3. **Then this playbook.** A hook that breaks rule 1 or 2 is cut, however catchy.

## The five steps, for a title and its media

1. **Stop: earn the first second.** *(practitioner)*
   - Borrow a shape readers already know (a list, a before/after, "how much does X really cost", a
     challenge, a reaction) and put one thing in it they can't predict. A brand-new format confuses; a
     fully predictable one bores.
   - Lead with the reader's gain or surprise, not the product. A line that reads like an ad gets
     scrolled past; name the product after the hook or let the visual show it.
   - The visual does half the stopping: one real artefact that reads in under a second at phone size
     (the actual screen, a real number, a before/after, a face). Not a logo on a gradient, not stock art.
2. **Stay: open a gap, then orient.** *(practitioner)*
   - Open a curiosity gap (Loewenstein's information-gap theory): a surprising number, a concrete
     contrast, a "that's me" scene. Close it in the body, never in the title. Use a question only where
     this skill's own rules allow one (several ban rhetorical questions).
   - In the first line, or the first 2 seconds of a clip, the reader knows where they are, who is
     talking, what kind of thing this is and what to watch for.
   - Authority shortcut: one real credential up front ("12 years in network security", "a 47k-star
     repo"), only when it is true, sourced and relevant.
3. **Feel: make it about them.** *(practitioner)*
   - Words a reader can picture: concrete nouns, numbers, scenes. If you can't picture the line,
     rewrite it.
   - Climb the why-ladder (means-end chain): feature, then benefit, then what the reader actually cares
     about (time, money, sleep, not being blocked). Title the deepest rung that is still true.
4. **Finish: pay off every promise.** This is what keeps a hook from being clickbait.
   - Chekhov's gun: everything the title or visual promises, the content delivers. Never promise what
     the content, the product facts or the app don't contain: no invented numbers, no fake urgency, no
     "you won't believe".
   - Accuracy beats hook. When the true version is less exciting, use the true version.
   - Cut every line that adds no new information; link beats with "but" or "therefore", not "and then".
5. **Send: make it worth forwarding.** *(practitioner)*
   - The sharer looks smart or generous for sharing it (Berger's social currency): a useful number, a
     free thing, a sharp insight.
   - It can be retold in one sentence. If it can't, the title is unclear.
   - Prefer high-energy emotion (surprise, humor, awe, a "finally") over flat information, kept honest.

## The title step

For each title-like field this skill writes (title, headline, caption, pitch, post opener):

1. Write **3 options** that each fit the field's limit and every rule-1 rule. Vary the shape, not just
   the words (for example a number-led line, a before/after, a "that's me" scene).
2. Run each option through the **checklist** below. An option that fails item 5 (pay-off) is out.
3. Output the **chosen option** in the field, and keep the **other 2 as alternatives** where the skill
   says (A/B ideas, a store experiment, the plan), each with its checklist result in a few words.

## The visual step

- **One real visual** per title or post: a screenshot of the real product, a demo clip, a before/after
  with real data, or a real number shown large. It reads in under a second at phone size.
- **Alt text** for every image the skill places or specifies: one or two plain sentences saying what
  the image shows and the point it makes ("The inbox with 3 AI draft replies ready to send"). Not
  "image of", not a keyword list, never a claim the image doesn't show.
- **No real visual available:** name the one to capture (which screen, which state) as a gap in the
  skill's usual marker or report line. Never generate a fake screenshot, mock data or a stock image to
  fill it.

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
  - The core-family writer: the X launch post in `x.md`, the opening lines of the LinkedIn post (the feed
    cuts the rest behind "see more"), and the email subject in `email-list.md`.
- **How alternatives are written:** each alternative is its own field-marked block right after the chosen
  value, with the same limits and the id `<field id>.alt-1` and `<field id>.alt-2`
  (`<!-- field: copy.tagline-60.alt-1 max=60 -->`); LinkedIn alternatives replace only the post's first
  two lines (`linkedin.opening.alt-1`, `launch-kit.md` → *Own channels*). Put one plain line under them,
  outside any fence:
  `Checklist: chosen 7/7; alt-1 6/7 (no real number); alt-2 6/7 (product first)`. `check_kit.py` checks
  alternatives like any other field. Platform guides copy the chosen value, never an alternative.
- **Where it does not run:** founder-voice files (hacker-news, r/programming, awesome-list pull requests)
  get no wording and no options; their brief keeps the platform's title rules. Each `reddit.md` section
  keeps one title in that subreddit's required format, as a draft the founder rewrites. Directory fields
  are descriptions: the copy test applies to them, not the three options.
- **Rules that win here:** the Product Profile is the only source of facts (rule 4); no superlatives (copy
  rule 2); the platform title rules in the family files (Show HN format, subreddit title formats, the
  Product Hunt tagline limit); no vote requests. The copy test (`launch-story.md` §2) covers checklist items
  4 and 5: an option that fails it is out. The X checklist (`launch-story.md` §3) still applies to the
  chosen X post; the hook is its first line.
- **The launch visual:** `assets.md` names one visual for each post channel in the plan (the X post, the
  LinkedIn post, the first Product Hunt gallery image, the GitHub social preview): a screenshot or demo
  clip of something the Product Profile says exists today, with its alt text in the `alt text` column.
  When none exists yet, `have` reads `missing` and `action` names the screen and state to capture. With
  the video track on, the brief's first 2 seconds show the real product or result and open the story's
  question (the villain), and every claim is also on screen as text.
- **Reviewer (Step 6):** a chosen title or visual that promises what the Product Profile does not support
  is blocking (check 1); a launch visual that is decoration (a logo on a gradient, stock art) or has no
  alt text is blocking; a title field without its two alternatives is minor.
