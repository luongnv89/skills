# Hooks, variants and testing

Supporting rules from 8 practitioner posts (sources at the end). They extend `strategy.md`; where they disagree with it, `strategy.md` wins for organic video. Every view, revenue or growth figure below is **the author's claim**, never a fact for the user's video or copy.

## Hook bank (Step 4)

Draft hooks from these families, then keep the 3 **most different** ones:

| Family | Shape | Software example |
|---|---|---|
| Confession | "I did X wrong for N years" | "I let my agent install 40 skills without reading one". First person: only as on-screen text the user confirms is theirs, or in their own voice, never spoken by an AI voice (SKILL.md rule 6) |
| Myth or tip | "Stop doing X" / "The X nobody tells you" | "Your test suite isn't slow. Your logs are." |
| Callout | Name the **situation**, never a personal trait | "If you get paged at 3 a.m. for the same error twice…" |
| Real question | Lifted from reviews, issues or support tickets, not invented | "Why does my agent ignore half its skills?" |
| Stat reveal | A counted, current, checkable number | "12 of 40 skills failed to load" (only when product-facts.md has it) |
| Versus | "X vs Y: which one are you?" | "Grepping logs vs reading one screen" |
| POV | "POV: you …" | "POV: the deploy worked and nobody knows why" |
| Reply | Answering a real comment or objection, price included | "'Why not just use grep?' Fair. Watch." |
| Dare or timely | A challenge, or a line with an expiry date | Only when the date is real |

**Hook gate.** A hook passes only if all of these hold:

1. **Stop:** a tired scroller at 11 pm would stop.
2. **Not generic:** ten other products couldn't run it word for word.
3. **True:** the product really delivers it.
4. **Short:** it's as short as it can be.
5. **Sound off:** it works muted, with **8 words or fewer** of on-screen text on frame 0 *(practitioner: Victor In Public: "Nobody reads 15 words in 2 seconds")*.
6. **Not the product:** it never shows the product, logo or UI (`strategy.md`).

*(practitioner: The Boring Marketer, Victor In Public)*

## Muted-first details

- **Captions run from frame 0.** The kit trims the voice's leading silence, so the first caption word is on screen at 0:00. Don't start the hook's `vo` with "So," or "Hey guys". A hook that opens mid-sentence is a known pattern *(practitioner: The Boring Marketer)*.
- **All words are set in HTML,** never inside a generated image: captions, numbers, end card. Models mangle small text *(practitioner: The Boring Marketer)*.
- **Product visuals are real screenshots or real command output.** Animate them with small motion only (`data-fx="zoom"`); large motion garbles detail.

## Variants: lock the body, test the hook (after Step 6)

When the user wants more than one video, or asks to test, use **hook variants**. Don't make ten versions of one idea.

1. **Keep the body:** one idea per video. Lock the body scenes and the ending.
2. **Choose hooks:** keep the 3–5 most different hooks from the bank, each with its own frame 0 and first line.
3. **Render each variant:** copy the project folder per variant (`<dir>-h2`, `<dir>-h3`), change only the hook scene in `storyboard.json` and `scenes.html`, and re-run `voice`, `render` and `check`. Each variant gets its own caption line 1 in `PUBLISH.md`, because identical captions read as duplicates.
4. **Post on separate days** *(practitioner: Victor, Trial Reels)*: never post two variants of one idea back to back. On Instagram, Trial Reels (shown to non-followers first) are the built-in way to test them; read the results after about 48 h.

The author reports that the same body got 30K–435K views depending on the hook alone (his claim) *(practitioner: Victor In Public)*.

**Batch planning, when the user asks for a content plan rather than one video:**

- **Mix:** at least 3 angles (reasons to care) × different formats, not remixes *(practitioner: The Boring Marketer)*.
- **80/20:** 80% proven formats, 20% experiments. Formats decay after a few months *(practitioner: Mau Baron, Samuel Beek)*.

## Reading results (Step 8 additions)

Use Tuan Le's metric → fix table first (`strategy.md` Step 5). Then add these checks:

- **View band:**
  - low views → hook;
  - middling views → retention or script;
  - high views with no signups, installs or stars → conversion: where the product appears, the CTA, the link *(practitioner: Mau Baron)*.
- **Per-video numbers to log:**
  - views;
  - average watch time (the primary signal);
  - % past 3 s;
  - shares or sends;
  - saves;
  - where the retention curve drops. If the drop sits on the CTA, move or shorten the CTA *(practitioner: Samuel Beek, Nicholas)*.
- **Outcomes next to views:** signups, installs, stars or downloads through a UTM link or a promo code *(practitioner: Mau Baron)*.
- **Patience:** don't call a winner before about 1,000 impressions, and change one thing at a time *(practitioner: The Boring Marketer)*.
- **Let the data pick:** the maker's own taste predicts poorly *(practitioner: Samuel Beek)*.
- **Clone winners first** (run it back), and expect them to burn out.

## Launch post copy on X (Step 7, launch intent)

- The post carries a problem with how the world works, proof of work, a contrarian take, and **one falsifiable number** from product-facts.md *(practitioner: Kyle Jeong)*.
- It has a hero (the user) and a villain (the old way, never a named competitor).
- Wrap a release in the continuing story, not "we shipped X".
- Invite real peers and users to launch day so the first replies and quotes are genuine. The skill drafts the invite text; the user sends it. Never ask for likes or reposts.

## Never adopt

These tactics appear in the sources and break platform rules or the law, or cost money:

| Tactic | Why not |
|---|---|
| Buying followers or views; paid view guarantees | Fake engagement, against platform ToS, and paid |
| Seeding comments from alt accounts or friends ("what app is that?") | Inauthentic engagement that deceives viewers |
| Undisclosed paid, gifted or equity-paid creators or posts | A material connection must be disclosed in the post itself (US FTC endorsement guides) |
| Warmed-up account farms, many accounts per person, clipping networks | Spam and inauthentic-behaviour rules |
| AI voice or avatar giving a testimonial, posing as a customer or expert, fake reviews or screenshots | Deceptive; the FTC rule on fake reviews covers AI-generated ones. AI may **demonstrate**, never claim use |
| Near-identical reposts made to dodge duplicate detection | Evading platform integrity systems |
| Bulk automated posting or API calls to social accounts | ToS and account bans; this skill never posts at all |
| "Comment APP and I'll DM the link" bots | Engagement-bait demotion risk and third-party DM automation. Use a plain link, the bio or a pinned comment |
| Scraping ad libraries or communities | Check the site's ToS; use the official UI or API |
| Another creator's numbers shown as the user's results | Unverifiable, and misleading |

## Sources

Primary X articles, read in full; all figures are the authors' claims:

- Victor In Public, "How I Create Instagram Trial Reels That Got +3M views/week" (https://x.com/victorinpublic/status/2125579409327280633; promotes a scheduling tool).
- Samuel Beek, "We went from 0 to 100K Instagram followers in 6 months" (https://x.com/SamuelBeek/status/2116507743003562130).
- The Boring Marketer, "The AI Ad Creative Masterclass" (https://x.com/boringmarketer/status/2122676452957049003; his sample is paid Meta ads, so it leans product-early, unlike organic).
- Startup Ideas Podcast, "Become a Cracked Marketer" (https://x.com/startupideaspod/status/2120222028108337379).
- Kyle Jeong, "The secret behind viral product launches" (https://x.com/kylejeong/status/2119925224334586085).
- Mau Baron, "How we ran a UGC army to $150k/month" (https://x.com/maubaron/status/2118738294452150361; written in partnership with a sponsor).
- Nicholas, "How we scaled our app to $40k/month with $0 spent" (https://x.com/nicholascalez/status/2117647942379057247; sponsored by a clipping platform).

They were found through Build Wiz AI Show episodes (2026-11-03 to 2026-12-10), which are secondary sources.

**Where the sources disagree:**

- **When the product appears.** Organic sources keep the product out of the hook; The Boring Marketer's paid-ads sample shows it in the first 2 s. This skill makes organic video, so the product stays late. A user who asks for a **paid ad** cut gets a note that the timing differs there.
- **Polish vs raw.** Structure beats polish, but the frames must stay clean and legible.
