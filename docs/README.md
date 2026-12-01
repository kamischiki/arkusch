# Arkusch website

A static site (no build step, no frameworks). Open `index.html` by double-click to preview it.

## Structure

```
index.html          the page
imprint.html        Impressum (name, address, arkusch e-mail)
privacy-app.html    privacy policy of the app (text mirrors the in-app policy)
privacy-site.html   privacy policy of this website
faq.html            frequently asked questions (content in FAQ_en/de/ua.json)
features/index.html clean Features route; features.html remains available for compatibility
.features-template.html source markup for generated Features pages
data-ownership/index.html clean data ownership route; data-ownership.html remains available for compatibility
.data-ownership-template.html source markup for generated data ownership pages
pricing/index.html clean Pricing route; pricing.html remains available for compatibility
.pricing-template.html source markup for generated Pricing pages
why-arkusch/index.html clean Why Arkusch route; why-arkusch.html remains available for compatibility
.why-arkusch-template.html source markup for generated Why Arkusch pages
privacy-app/          clean app privacy route; privacy-app.html remains available for compatibility
privacy-site/         clean website privacy route; privacy-site.html remains available for compatibility
faq/index.html      clean FAQ route; faq.html remains available for compatibility
css/
  tokens.css        colours, radii, spacing, type scale, copied from AppTheme.swift
  base.css          reset, typography, focus styles, skip link
  components.css    header, switches, buttons, feature rows, reels, footer
  sections.css      page-level layout (hero, intro, story, legal)
js/
  config.js         store links, contact e-mail, reels  <- edit this
  i18n.js           language engine (EN / DE / UK)
  plans.js          Free vs PRO lists (move a feature between plans by changing its tier)
  stores.js         turns buttons into links or "coming soon" based on config.js
  reels.js          renders video clips from config.js
  main.js           wires it all together
i18n/               en.js, de.js, uk.js  <- all visible text lives here
                    legal-en.js, legal-de.js, legal-uk.js  <- text of the two privacy pages
fonts/              Montserrat (self-hosted, SIL OFL) + fonts.css
images/screens/     app screenshots (webp)
images/brand/       leaf logo (dark + light), favicon, link-preview image,
                    creator.jpg (your photo), signature.svg + signature-light.svg
videos/             put your reel .mp4 files here
```

## Everyday edits

- **Text or translations:** edit `i18n/en.js`, `de.js`, `uk.js`. Keys are identical in all three.
- **App Store / Mac links:** set `ios.url` and `mac.url` in `js/config.js`. While a url is empty, the button shows "coming soon".
- **Your photo:** replace `images/brand/creator.jpg` (portrait, 4:5, about 800 x 1000 px). Keep the file name.
- **Free vs PRO:** open `js/plans.js` and change a feature's `tier` between `"free"` and `"pro"` (or reorder the lines). Titles and descriptions are in `i18n/*.js` under `pl.<key>.t` and `.d`. The two feature rows marked PRO in `index.html` carry a `badge`; keep them in sync.
- **Contact e-mail:** `contactEmail` in `js/config.js` (used by the homepage's "Write me" and footer links, and written into static privacy and Impressum pages). Set `imprintUrl` only if you want the footer to point elsewhere than `imprint.html`.
- **Privacy pages:** text lives in `i18n/legal-*.js`. Keep the app privacy policy in sync with the app, then run `python3 docs/prerender.py https://arkusch.kamischiki.de --privacy-app-only` to update only its crawlable language pages.
- **FAQ:** edit `FAQ_en.json`, `FAQ_de.json` and `FAQ_ua.json`. Add `sections` with a `title` and an `items` array of `question` and `answer` strings. Answers support `**bold**`, `*italic*`, `` `code` ``, paragraphs and `- ` bullet lines. The `/uk/` page reads `FAQ_ua.json`; empty German or Ukrainian data falls back to English. The generated FAQ uses native `<details>/<summary>` and has no runtime JavaScript. After editing any FAQ JSON, run `python3 docs/prerender.py https://arkusch.kamischiki.de --faq-only` from the repository root. This regenerates `/faq/`, `/de/faq/` and `/uk/faq/` alongside the compatible `.html` URLs, and refreshes the multilingual sitemap.
- **Features page:** edit `.features-template.html` for structure and the existing shared `f1.*` through `f5.*` and `pl.fields.*` strings in `i18n/*.js` for copy. Run `python3 docs/prerender.py https://arkusch.kamischiki.de --features-only` to rebuild `/features/`, `/de/features/` and `/uk/features/` plus their compatible `.html` URLs.
- **Data and backups page:** its sections reuse the `data-ownership` and `finances` topics in `FAQ_en.json`, `FAQ_de.json` and `FAQ_ua.json`. Edit `.data-ownership-template.html` for structure, and run `python3 docs/prerender.py https://arkusch.kamischiki.de --data-ownership-only` to rebuild `/data-ownership/`, `/de/data-ownership/` and `/uk/data-ownership/` plus their compatible `.html` URLs.
- **Pricing page:** edit `.pricing-template.html` for structure. Plan lists are generated from `js/plans.js` and localized `pl.*` strings; the comparison reuses the existing `why.*` copy. Run `python3 docs/prerender.py https://arkusch.kamischiki.de --pricing-only` to rebuild `/pricing/`, `/de/pricing/` and `/uk/pricing/` plus their compatible `.html` URLs.
- **Why Arkusch page:** edit `.why-arkusch-template.html` for structure and reuse `why.*` strings in `i18n/*.js`. Run `python3 docs/prerender.py https://arkusch.kamischiki.de --why-only` to rebuild `/why-arkusch/`, `/de/why-arkusch/` and `/uk/why-arkusch/` plus their compatible `.html` URLs.
- **Privacy pages:** edit `privacy-app.html` and `privacy-site.html` for structure, and `i18n/legal-*.js` for translated copy. Run `python3 docs/prerender.py https://arkusch.kamischiki.de --privacy-only` to rebuild both policies in all three languages, including their clean routes and compatible `.html` URLs. Contact links are generated statically; these pages and Imprint do not load runtime JavaScript.
- **SEO metadata:** localized page titles (50-60 characters) and descriptions (140-155 characters) live in `i18n/*.js` and `i18n/legal-*.js`; the generator validates these limits. Run `python3 docs/prerender.py https://arkusch.kamischiki.de --seo-only` to refresh metadata, social cards, structured data, canonical/hreflang links, sitemap and robots without rebuilding page bodies or clips. It also removes runtime scripts from static FAQ, privacy and Imprint pages.
- **Localized homepages:** after changing shared homepage markup or translations, run `python3 docs/prerender.py https://arkusch.kamischiki.de --home-only` to rebuild only the German and Ukrainian homepage copies from `index.html` and `i18n/de.js` / `i18n/uk.js`.
- **Canonical domain:** if you change the public domain, run `python3 docs/prerender.py https://arkusch.kamischiki.de --seo-only` to refresh canonical URLs, `og:url`, hreflang, sitemap and robots metadata without rebuilding page bodies or clips.
- **Language/theme controls and navigation:** run `python3 docs/prerender.py https://arkusch.kamischiki.de --controls-only` to migrate language controls, point the top-nav Privacy link to the standalone App Privacy page, and sync browser theme colors without rebuilding page bodies or clips. Website Privacy remains linked in the footer.
- **Reels:** copy the `.mp4` into `videos/`, add an entry to `reels` in `js/config.js`. The section stays hidden while the list is empty. Tips: 720p, H.264, a few MB each, add a `poster` image.
- **Colours and appearance:** `css/tokens.css`. Shared pages use these palette, spacing and type tokens; light/dark appearance follows the visitor's operating-system color-scheme preference. After changing `--theme-color-light` or `--theme-color-dark`, run `python3 docs/prerender.py https://arkusch.kamischiki.de --controls-only` to sync browser theme-color metadata across the static pages.

## Publish on GitHub Pages

1. Create a repository and upload the contents of this folder (so `index.html` is at the top level).
2. Settings, Pages, "Deploy from a branch", branch `main`, folder `/ (root)`.
3. The site appears at `https://<account>.github.io/<repository>/` a minute later.

All paths are relative, so it works under a sub-path as well as on a custom domain.

## Before going live

- Replace the placeholder `images/brand/creator.jpg` with your photo.
- Check `privacy-site.html` (keys `ps.*`) against your real setup; paste the app's own German and Ukrainian policy texts into the `pa.*` keys so they match the app word for word.
- Have the German and Ukrainian texts proofread by a native speaker.
- Official App Store badge: Apple asks that you use its own badge artwork (Apple's marketing resources page). The current buttons are plain text.
