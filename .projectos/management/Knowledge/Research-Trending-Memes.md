---
type: knowledge
topic: research-trending-memes
project: shitpost-bot
---

# Trending-topic memes from internet footage — feasibility (BOT-038, first pass, 2026-12-18)

Question from the owner: can the bot follow the day's agenda and make 10-second memes that do not cross lines, possibly by cutting short clips from films, series and news? This is a research note, not a decision. No scraping, downloading or publishing was done.

## Findings

### 1. Copyrighted film / series / news clips — high risk, not recommended

- **Platform enforcement.** Instagram relies on automated copyright matching for video and audio in Reels; crediting the owner, adding a disclaimer or owning a copy does not protect a clip. Repeated claims lead to temporary suspension and, under the repeat-infringer policy, account removal ([Digital Trends](https://www.digitaltrends.com/social-media/instagram-scammers-are-holding-creators-accounts-hostage-with-copyright-strikes/), [Malwarebytes](https://www.malwarebytes.com/blog/news/2026/09/copyright-scammers-get-instagram-accounts-suspended-and-demand-payment), [The IP Press](https://www.theippress.com/2026/08/04/why-your-viral-reel-got-muted-the-hidden-copyright-system-of-instagram-everyday-ip/)). An automated account that posts daily would accumulate claims quickly.
- **Turkish law.** FSEK has no fair-use doctrine. The quotation exception (Art. 35) is narrow, requires source citation, is narrower for commercial use, and it is unsettled whether cinematographic works can be quoted at all ([GÜN + Partners](https://gun.av.tr/insights/updates/freedom-of-quotation-in-cinema-works), [Mondaq](https://www.mondaq.com/turkey/music-and-the-arts/1426682/freedom-of-quotation-in-cinema-works), [influencer guide 2026](https://bilalalyar.av.tr/influencer-telif-hakki-muzik-gorsel-2026/)). There is no separate parody exception.
- **Reach.** Meta (July 2025) demotes reposted/duplicate videos and can cut distribution of everything an account posts if it repeatedly reuses others' content; stitching clips or adding a watermark does not count as a meaningful change ([Meta creators blog](https://creators.facebook.com/blog/combating-unoriginal-content), [TechCrunch](https://techcrunch.com/2025/07/14/following-youtube-meta-announces-crackdown-on-unoriginal-facebook-content)). Coverage is about Facebook; the Instagram equivalent is not confirmed in these sources.
- **Project history.** Issue #1 deliberately rejected stock/downloaded footage (DEC-033).

**Verdict: no-go** for scraping or cutting copyrighted film, series or news footage.

### 2. Trend signal (text only) — feasible

- Google Trends has no official API, but its public "Trending Now" daily RSS works per country (geo=TR), roughly the top 20 terms, updated about hourly ([Google Trends TR](https://trends.google.com/trends/trendingsearches/daily?geo=TR)). The feed URL and fields must be tested before relying on it.
- Other candidates to compare in the next pass: news RSS of Turkish outlets (headlines only, as a signal), Reddit/X trending (API terms and cost).

**Verdict: go** for using trends and headlines as *text input* to the script generator. Headlines are signals, not footage.

### 3. A built-in safety gate exists in the Instagram API

The Instagram API with Facebook Login offers early copyright detection for media created through the content publishing API: `GET /{ig-container-id}?fields=copyright_check_status` before publishing (status `completed`/`in_progress`/…, `matches_found`, matched segments and the owner's policy, e.g. MUTE/BLOCK), and `copyright_check_information` on published media ([Meta docs](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/copyright-detection)). The bot can refuse to publish when `matches_found` is true.

## Recommended direction (for owner approval)

1. **Topic** from trends/headlines (text).
2. **Script**: a 10-second meme angle written by the LLM, filtered by a content policy (see below) before Telegram approval.
3. **Visuals**: only material we generate or may use — mflux images with edit effects (BOT-036, BOT-037), Kling single-shot video (paid, opt-in), and text-over-video formats. No third-party footage.
4. **Review**: Telegram approval as today, plus the API copyright check on the container before publishing.

### Content policy to define (open)

No depictions of real people's faces or voices; no jokes about disasters, deaths or victims; no claims of fact about real events beyond the headline; no partisan political targeting; no defamation. Needs owner sign-off; to be enforced by an LLM classifier plus human approval.

## Still open for the next pass

- Instagram-specific originality and reach rules (not confirmed here).
- Licence terms of candidate footage libraries with commercial reuse, if ever wanted (currently out of scope per DEC-033).
- Test of the Google Trends RSS endpoint and of `copyright_check_status` on a real container (needs working Instagram credentials).
- Meta's labelling rules for AI-generated media ("AI info").
