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

## In this skill (viral-product-evaluator)

- **The hook check (Phase 2):** rate the landing page's **hook** as one sequence: the `<title>` and hero
  headline, the subheadline or first line, and the hero visual plus the `og:image` / `twitter:image`.
  Give each of the 5 steps PASS / PARTIAL / FAIL with quoted evidence:

  | Step | PASS when |
  | --- | --- |
  | Stop | A familiar shape with one unexpected element; the reader's gain or surprise comes before the product name; a real visual (the product's own screen, a number, a before/after) reads in under a second |
  | Stay | The headline opens a gap the page closes; the first screen says what this is, for whom, and why to trust it (one real credential, if any) |
  | Feel | Concrete words a reader can picture; the line sits on the reader's outcome, not the feature |
  | Finish | Everything the headline and visual promise is delivered on the page or in the product; no invented number, fake urgency or bait |
  | Send | Retellable in one sentence; the `og:image` is a real artefact (not only a logo) and the share card reads at phone size |

- **Finish outranks the rest.** A hook that over-promises is a FAIL on Finish even when Stop and Stay
  pass, and its fix is the true version, never a bigger promise.
- **It does not change the Virality Score.** The 32 principles and `scripts/virality_score.py` stay the
  only score; the hook check is reported next to it as `Hook check: N/5 PASS`.
- **Fixes:** a FAIL or PARTIAL feeds the top fixes. A headline fix gives 3 candidate headlines checked
  against the checklist, with the recommended one first; a visual fix names the real screen to capture
  and its alt text. Never propose a number or credential the evidence does not show.
- **Judgment:** Stop, Feel and Send are `judgment` calls; tag them low-confidence like the other
  `judgment` principles.
- **No landing page** (a codebase-only run): write `Hook check: not run (no landing page)` instead of five
  FAILs; the LP principles already carry that gap.
