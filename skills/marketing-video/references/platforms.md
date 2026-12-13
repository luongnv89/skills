# Platforms: files, limits, copy and labels

Researched from each platform's own help centre and developer docs on 2026-12-12. Third-party sources are marked *unofficial*. Platforms change limits often, and their pages contradict each other (noted below). The kit's presets are conservative choices that fit every account tier. When the user's own upload screen shows a higher limit, that screen wins.

## Which file goes where

| Platform | File | Size | Length the kit allows | Why that cap |
|---|---|---|---|---|
| TikTok | `out/vertical.mp4` | 1080×1920 | ≤ 180 s | The Direct Post API gives every creator 3 min (10 min max) [11][12]. The app and web allow longer [9][10] |
| Instagram Reels | `out/vertical.mp4` | 1080×1920 | ≤ 180 s | Reels can run 20 min, but Instagram doesn't recommend reels over 3 min to new audiences [19]. The API allows 3 s–15 min, ≤ 300 MB and ≤ 25 Mbps [20] |
| Facebook Reels | `out/vertical.mp4` | 1080×1920 | ≤ 90 s | The app accepts any length [27], but the Reels publishing API is 3–90 s, 9:16 only [28] |
| YouTube Shorts | `out/vertical.mp4` | 1080×1920 | ≤ 180 s; **≤ 60 s with any third-party music** | A Short over 1 min with any copyright claim is blocked worldwide [33] |
| X | `out/x.mp4` (720×1280), or `out/x-landscape.mp4` | 720×1280 / 1280×720 | ≤ 140 s | The help centre's portrait maximum is 1200×1900 at ≤ 40 fps, so 1080×1920 can be refused. Non-Premium is 140 s / 512 MB [2]. Premium limits disagree across X's own pages (≈ 2 h to 6 h) [1][3][4] |
| YouTube | `out/landscape.mp4` | 1920×1080 | ≤ 15 min | 15 min until the account is verified [36] |
| Instagram feed / square | `out/square.mp4` | 1080×1080 | ≤ 60 s | Kept for feed posts and X if asked |

Make `out/x.mp4` with `mvideo.py render <dir> --format vertical` and then `mvideo.py x <dir>`. It is a downscale of the vertical cut, with no re-render. The kit encodes H.264 High with yuv420p at 30 fps, a 1 s closed GOP, AAC-LC at 48 kHz and 192 kbps, `+faststart`, and audio at −14 LUFS. YouTube wants a GOP of half the frame rate [35], while Meta wants 2–5 s [26]; the kit's 1 s is a compromise (its own choice, not from either platform). `check` blocks a file over 300 MB or 25 Mbps, the strictest limits (Instagram's API).

## Safe zone (9:16, 1080×1920)

Keep text, faces and the CTA out of these strips:
- **Top 270 px** and **bottom 680 px**;
- **left 120 px**;
- **right 120 px**, widening to **300 px below y = 840**, where TikTok's button column sits.

These figures are the union of three official **ads** guides:
- TikTok's In-Feed template [16], measured: 240 / 660 / 120 / 120, and 300 on the right below y = 840;
- Meta's Reels ads guide [24]: 14% / 35% / 6%;
- Google's Shorts ads page [43]: 10% top, 25% bottom, 10% right.

Applying them to organic posts is practitioner consensus, not an official rule. X publishes no safe zone. The template's vertical layout uses these margins, and captions sit just above the bottom strip.

## Post copy limits

| Platform | Field | Limit | Notes |
|---|---|---|---|
| X | post | 280 characters; a link counts as 23 | Premium allows 25,000, but write one short post, not a thread [5]. Videos ≤ 60 s loop [2] |
| TikTok | caption | 2,200 (API) | The in-app 4,000 is *unofficial* [12][18]. Cover: pick a frame or upload one [9][10] |
| Instagram | caption | 2,200; **≤ 5 hashtags** | The current help centre allows 5 tags per post [21]; the API's 30 is outdated [20]. Cover: a frame or an uploaded image [19] |
| Facebook | description | no official limit found | Same copy as Instagram; cover selectable [27] |
| YouTube / Shorts | title / description | 100 / 5,000 [37] | A custom Shorts thumbnail needs a verified account [38] |

Copy rules for every platform:
- **Line 1 continues the hook's curiosity.** Don't repeat it word for word.
- **Line 2 is one call to action:** link, bio, or a comment question. Never "like and repost".
- **Hashtags:** niche ones only, within each platform's cap. X gets none, which saves characters.
- **One copy per variant:** identical captions on hook variants read as duplicates.
- **Facts:** only from `product-facts.md`.

Count every copy's characters and write the count next to it in `PUBLISH.md`. For X, count the way X does: every link is 23 characters whatever its length, a bare domain like `example.com` included, and emoji and CJK characters count as 2 (`python3 -c 'import re,sys; t=re.sub(r"(https?://)?[\w-]+(\.[\w-]+)*\.[a-z]{2,}(/\S*)?", "x"*23, sys.argv[1]); print(sum(2 if ord(c) > 0x10FF else 1 for c in t))' "<text>"`). For the other platforms a plain `len()` is enough.

## AI and branded-content labels

What applies to this skill's videos (AI voice-over, generated motion graphics, real screen captures, no realistic people):

| Platform | AI label | Commercial disclosure |
|---|---|---|
| TikTok | **On.** A realistic AI voice counts as realistic AI audio, which must be labelled; TikTok says the label doesn't reduce reach [13] | **Required even for your own product:** the content-disclosure toggle, then "Your brand" / Promotional content [14] |
| Instagram | **On when the voice sounds human.** Unlabelled realistic AI audio is kept out of recommendation surfaces such as Reels [22][30] | The paid-partnership label only when a partner brand is involved; not for your own product [23][32] |
| Facebook | **On when the voice sounds human.** Since 2 Dec 2026, unlabelled realistic AI content can't be recommended [29][30] | Same as Instagram [32] |
| YouTube / Shorts | **Usually off.** Disclosure covers realistic content only; animation, infographics and a clone of your own voice are exempt. A cloned real person's voice, or AI music as the focus, needs it [39][40] | The paid-promotion box only for a sponsorship or endorsement [41] |
| X | **None required.** Only deceptive or harmful synthetic media is restricted [6] | Write "Ad" or "Promoted content" for a paid partnership [7] |

Tools that embed C2PA Content Credentials can trigger automatic AI labels that can't be removed [13][30][39]. The kit's edge-tts and Chrome output carry none.

`PUBLISH.md` lists, per platform, the exact toggle to switch on. The user sets it in each app, because the skill never posts.

## Sources

- [1] https://help.x.com/en/using-x/premium-longer-videos
- [2] https://help.x.com/en/using-x/x-videos
- [3] https://help.x.com/en/using-x/x-premium
- [4] https://docs.x.com/x-api/media/quickstart/best-practices
- [5] https://help.x.com/en/using-x/types-of-posts
- [6] https://help.x.com/en/rules-and-policies/authenticity
- [7] https://help.x.com/en/rules-and-policies/paid-partnerships-policy
- [9] https://www.tiktok.com/support/faq_detail?id=7581820704895703564
- [10] https://www.tiktok.com/creator-academy/en/article/tool-web-creation-intro
- [11] https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide
- [12] https://developers.tiktok.com/doc/content-posting-api-reference-direct-post
- [13] https://www.tiktok.com/support/faq_detail?id=7636670084747893268
- [14] https://support.tiktok.com/en/business-and-creator/creator-and-business-accounts/promoting-a-brand-product-or-service
- [16] TikTok In-Feed safe-zone template (ads help, zip download)
- [18] https://postmesa.com/blog/tiktok-video-size (*unofficial*)
- [19] https://www.facebook.com/help/instagram/225190788256708
- [20] https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media
- [21] https://help.instagram.com/351460621611097
- [22] https://www.facebook.com/help/instagram/761121959519495
- [23] https://www.facebook.com/business/help/2359901354225584
- [24] https://www.facebook.com/business/ads-guide/update/video/instagram-reels
- [26] https://www.facebook.com/business/help/1197310377458196
- [27] https://www.facebook.com/help/166707406722029
- [28] https://developers.facebook.com/documentation/video-api/guides/reels-publishing
- [29] https://creators.facebook.com/blog/evolving-our-approach-to-labeling-ai-generated-content
- [30] https://transparency.meta.com/enforcement/taking-action/transparency-for-ai-generated-media
- [32] https://www.facebook.com/business/help/653146638176520
- [33] https://support.google.com/youtube/answer/15424877
- [35] https://support.google.com/youtube/answer/1722171
- [36] https://support.google.com/youtube/answer/71673
- [37] https://support.google.com/youtube/answer/57407
- [38] https://support.google.com/youtube/answer/72431
- [39] https://support.google.com/youtube/answer/14328491
- [40] https://support.google.com/youtube/answer/15447836
- [41] https://support.google.com/youtube/answer/154235
- [43] https://business.google.com/us/ad-solutions/youtube-ads/shorts-ads
