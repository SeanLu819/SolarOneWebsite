# Changelog

All notable changes to this project will be documented in this file.

v1.10.x 系列保留全文；更早版本按年份归档到 `docs/changelog/`，见文末索引。

## v1.10.48 - 2026-12-16

### feat: contrast pass, language-menu ARIA, no-JS nav, modal cookie banner
### and the media/prefetch close-out

Three batches under one version: `ba7a438` (UI/a11y), `e313039` (repo
hygiene) and this session's close-out. No content or design change.

* **Contrast (`ba7a438`).** `--accent` as body text on `--bg` measures
  3.05:1, below AA. The eight body/small-text uses now go through
  `--accent-text`; the four hover states that *lightened* the accent
  (`.btn-primary:hover`, the detail-page primary button, the contact submit)
  now darken to `--accent-deep` (white text ≈8:1) instead of the 4.13:1
  hover, and the light theme's footer brand name uses accent +40% white
  (5.8:1). The dead `--accent-hover` token is gone from base.css and from
  the inline critical CSS. Guard: `tests_contrast_accent.py`.
* **Language menu ARIA (`ba7a438`).** Both triggers are disclosures
  (`aria-haspopup` / `aria-expanded` / `aria-controls` with per-instance
  ids), `aria-expanded` follows `.open`, Escape closes the menu and returns
  focus to the button without also closing the mobile drawer, and the
  desktop `aria-label` goes through gettext. Guard:
  `tests_a11y_lang_nav.py`.
* **No-JS mobile navigation (`ba7a438`).** Under 1024px the nav was
  JS-only, so disabling JS left the site with no navigation at all;
  `html:not(.js)` now turns the same links into a wrapping second row and
  hides the inert hamburger (behaviour with JS is pixel-identical).
* **Carousel thumb labels (`ba7a438`).** `forloop.counter` inside
  `{% blocktrans %}` produced the malformed msgid "View image
  %(forloop.counter)s"; all three templates bind it with
  `{% blocktrans with counter=… %}`, and the six catalogs drop the old
  msgid. Guard: `tests_carousel_thumb_aria.py`.
* **Orphan `.po` entries pruned (`e313039`).** msgids with no template or
  Python reference left were removed (ar/de/es/fr/ru 48 each, en 42), order
  and CRLF preserved, `.mo` recompiled with polib — the catalog diff is
  exactly the removed entries. The changelog history moved to
  `docs/changelog/CHANGELOG-2026.md` (this file keeps the full v1.10.x
  series), and four root-level audits were archived under `docs/archive/`.
* **Language menu opens on the current language.** `openLangMenu()` used
  to focus the *first* option, so a `/fr/` visitor tabbed through five
  unrelated entries to reach their own; it now focuses
  `.lang-switch-option.active` and only falls back to the first option. The
  old "focus the first option" contract was rewritten, not deleted.
* **Cookie banner is really modal.** It already carried `aria-modal`, but
  Tab still walked the page behind it. Every sibling of the banner now goes
  `inert` while it is open and is released on accept/reject/Escape — the
  same treatment the mobile drawer (N-17) already had. The banner itself is
  skipped, focus still enters it after the background is inert, and the
  pre-existing focus guard was updated to the new open sequence.
* **`/media/` is a development-only route.** `solarone/urls.py` registered
  `django.views.static.serve` for `/media/` unconditionally, but production
  serves `MEDIA_ROOT = static/media` through the CDN and `vercel.json`
  excludes `static/**` from the function bundle — the route could never
  serve a file there, it only added a `serve()` pattern to every
  resolution walk. It is now registered only under `DEBUG`, with a guard
  for both directions (404 without DEBUG, 200 with a real file locally).
* **List pages prefetch their galleries.** `_enrich_product()` /
  `_enrich_project()` read `images.all()` per card, so `/products/` ran
  ~49 SQL statements for 24 products (24 of them image lookups). Both list
  loaders now `prefetch_related('images')` (detail loaders already did),
  and `ProductListQueryCountTests` pins the loader at 2 queries and the
  whole page at a constant count as the catalogue grows — the anti-N+1
  invariant, not a magic number.
* **Metadata caught up.** Test counts, line counts and module counts in
  `AGENTS.md` (two entries contradicted each other) and the CI header now
  quote measured values.

## v1.10.47 - 2026-12-14

### perf: fonts as one variable face per subset, image dimensions, source
### recompression, orphan-variant pruning, RTL + no-JS visual review

Performance/images batch only — no content, copy or design changes.

* **Fonts (28 faces -> 7).** The four `inter-<subset>-{400,500,600,700}.woff2`
  files per subset were byte-identical copies of the *same* variable font
  (`fvar` wght axis 100–900, verified with fontTools, not by eye). Each weight
  the render stacks requested was therefore a separate URL and a separate
  download of the same 48 KB. Each subset is now declared once with
  `font-weight: 100 900` and the file renamed `inter-<subset>-var.woff2`;
  the 21 duplicate files are deleted. `static/fonts/` 1002.9 KB -> 362.7 KB,
  and an English page fetches Inter once instead of three or four times.
  Rendering is unchanged (the browser already clamped the variable instance to
  the requested weight). IBM Plex Mono stays static (400/500/600 x 5 subsets).
* **First-screen font preload.** `base.html` now emits
  `<link rel="preload" as="font" type="font/woff2" crossorigin>` for
  `inter-latin-var` (skipped on `/ar/`, which uses the platform Arabic stack
  per P1-15), adds `inter-cyrillic-var` on `/ru/`, and preloads
  `ibm-plex-mono-latin-400`. `crossorigin` is mandatory — fonts fetch in CORS
  mode even same-origin.
* **Image width/height.** New build-time `IMAGE_SIZES` table in
  `pages/static_index_data.py` (canonical path -> intrinsic pixels, content
  hashes stripped, `_variants/` skipped), an `intrinsic_size()` resolver with a
  disk fallback for local/CI, and a `{% img_wh %}` template tag. Applied to
  `/products/<slug>/` (9 tags), `/projects/` and `/stadium-lighting/`.
  Values are the real source dimensions — never an invented ratio; media/CDN
  URLs emit nothing.
* **16 oversize sources recompressed.** All files >300 KB (5.81 MB total,
  largest 466 KB) re-encoded in place to <=300 KB: 5.81 MB -> 4.27 MB
  (-26%), ICC profiles preserved, quality chosen by a PSNR floor (>=36 dB,
  >=33.3 dB for two stubborn frames). Alpha cut-outs are scored on visible
  pixels only — whole-frame PSNR is meaningless once libwebp premultiplies
  transparent RGB. The 48 affected responsive variants were regenerated.
* **Orphan variants: `--prune-orphans` (opt-in, default never deletes).**
  `prune_orphan_variants()` maps each `name~<w>w.webp` back to its source and
  removes the variant when the source is gone, then drops emptied directories.
  `gen_image_variants.py` exits non-zero when any source still lacks a variant
  (`errors`), and `build.sh` now fails the build on that exit code instead of
  continuing. First run: 252 orphans / 10.61 MB deleted (1239 -> 987 variants,
  47.45 MB -> 36.84 MB); a follow-up generation pass creates 0 and reports 0
  errors.
* **Visual review: locales + no-JS round.** `visual_review.py` default paths
  now include `/ar/`, `/ar/products/`, `/ar/stadium-lighting/`, `/fr/` and
  `/ru/products/` (RTL and cyrillic/latin-ext had zero screenshot coverage),
  and every page runs twice: JS enabled and `java_script_enabled=False`
  (dark only, since the theme is injected by script). The no-JS round takes its
  screenshot over CDP `Page.captureScreenshot` — Playwright's screenshot waits
  for `document.fonts.ready` via an injected script, which never resolves once
  JS is disabled (30 s timeout on any page that uses a webfont).
* **Guards.** Font guards rewritten rather than relaxed (variable weight-range
  coverage, `== 22` declared files, cyrillic range expansion, new
  preload test); new `IntrinsicImageSizeTests` (real pixels, hash stripping,
  `_variants` skip, all three target pages); prune/error/build.sh fail-closed
  guards; visual-review guards now resolve each path under its own language
  and assert the no-JS round exists. `StaticIndexBuildTests` expected
  dictionary updated for the new `sizes` key.

## v1.10.35 - 2026-10-19

### fix: H-tag audit batch 2 — list-page levels, /projects/ H1 copy, About privacy block

Second half of the 2026-10-19 H-tag audit (`docs/h_tag_audit_2026-10-19.md`),
all three items decided by the site owner:

* **Problem 1 (plan B)**: card titles on `/products/`, `/projects/` and
  `/news/` promoted H3 -> H2 — no more H1 -> H3 level skips. Zero visual
  change: the classes carry every style, and each now spells the old UA
  top margin explicitly (an H3's UA default is 1em, an H2's is 0.83em, and
  base.css has no global reset).
* **Problem 2**: `/projects/` H1 "Trusted Worldwide" (keyword-free, a
  near-duplicate of `/about/`'s H1) replaced with "Our Lighting Projects",
  translated into fr/es/de/ru/ar. "Trusted Worldwide" stays on the home
  page, where it is not a duplicate.
* **Problem 5**: the duplicated privacy block (H2 + 3 H3) removed from
  `/about/`; the full six-section version lives on `/privacy/`. The cookie
  banner's "Privacy Policy" link pointed at the removed `about#privacy`
  anchor and now goes to `/privacy/` itself.

Guard: `pages/tests_heading_semantics.py` extended — no level skips on all
three list pages (with an anti-vacuum card assertion per page and a seeded
news article, since `get_news` is DB-only by design), the new H1 copy in
English and all five locales (non-empty, not the English fallback), and the
About page free of privacy headings / dead anchors. Mutation-probed: 7/7
reverts turn the guards red (probe v1's opening-tag-only mutation produced
invalid HTML and passed for the wrong reason — v2 swaps complete tag
pairs), restores byte-identical.

## v1.10.34 - 2026-10-19

### fix: heading semantics on /contact/ and product detail pages (H-tag audit)

From the 2026-10-19 full-site H-tag audit (`docs/h_tag_audit_2026-10-19.md`):

* `/contact/`: the company name under H1 "Contact Us" was an **H3**
  (H1 -> H3 level skip). Now an H2, sibling of "Agents & Distributors".
  The inline style keeps the old pixel metrics — the previous H3 relied on
  the UA default `margin-block-start: 1em` (of its 1.05rem font), so the new
  H2 spells `margin: 1em 0 24px` explicitly.
* `/products/<slug>/` (detail layout): "Request a Sample" is a CTA, not a
  document section — its title moved from `<h3>` to a `<p>` with the same
  class (all visuals come from the class), removing a non-section heading
  from the outline.

Guard: `pages/tests_heading_semantics.py` — parses rendered HTML (style /
script / comment blocks stripped first: the product template's inline CSS
documents the v1.10.20 heading change with literal `<h2>` examples inside a
CSS comment, which a naive scan pairs with a far-away real `</h2>` and
swallows the real H1). Asserts the company name is H2, no level skips on
`/contact/` and every product page (both layouts), and the CTA title is a
`<p>` on all 21 detail-layout products. Mutation-probed: reverting either
fix turns 23 assertions red; restore is byte-identical.

Audit correction: `product_overview.html` is **not** a dead template —
`Product.page_layout = 'overview'` renders it for the 3 series landing
pages (m-series, rgb-rgbw, accessory) through the product detail view.

## v1.10.33 - 2026-10-19

### fix: news body figures now bind in production (Whitenoise hash)

Production serves static URLs with a Whitenoise hash infix
(`chart-global-market-size.bb4fc8b043bc.webp`), while `{{figure:…}}` markers in
article copy spell the bare file name. `news_body._build_lookup` matched only
the exact base name, so **every marker silently unbound on Vercel since
v1.10.4**: all figures degraded to the top grid, the body rendered as plain
paragraphs, and `figcaption` never rendered. Locally (no hash) it always worked,
which is why tests never caught it.

Fix: the lookup now also accepts the de-hashed base name (`_bare_name`),
applied to both the seed and DB paths; `_image_key`'s fallback strips the hash
too. Markers spelling the full hashed name keep working. Guards:
`NewsFigureHashedUrlBindingTests` (3 tests, incl. an end-to-end seed check that
injects a hash into every image URL), verified with a mutation probe.

Side effect: the figcaption translations shipped in v1.10.32 now actually
render on production news pages.

## v1.10.32 - 2026-10-19

### i18n: news figure alt + caption now localized

Every news gallery figure carried an English-only `alt` (and an English
`caption` rendered directly beneath it), so a French or German article showed a
localized headline and body over an English figure description. The `alt`/`caption`
on each of the five seeded news figures now carry `alt_translations` /
`caption_translations` for fr/es/de/ru/ar; `pages.views.data_loaders` resolves
them per `lang` and falls back to the English base.

- `NewsImage.alt_translations` / `caption_translations` (JSONField) + migration
  `0037`; seed JSON is the source of truth, so `regenerate_seed` carries the
  translations into the build artifact.
- `NewsImageAltI18nTests` guards the five-language coverage, the `/fr/` rendering
  (translated, not English), the `/en/` fallback, and DB↔seed parity. A mutation
  probe confirms the guard fails when one translation is dropped and restores
  cleanly.
- Figure placement is unchanged: markers bind by image URL basename, not `alt`,
  so localizing `alt` never disturbs figure layout.

## v1.10.31 - 2026-10-19

### Content: news article bodies are translated at last

Every non-English news article read as a translated headline over an English
body. The v1.10.12 F-batch had translated `title` and `summary` but left
`content` untouched, and nothing failed loudly — `translate()` falls back to
English by design. The gap survived because `scripts/gen_i18n_inventory.py`
never enumerated news at all, so the field was never listed as owing.

All three articles now carry a fr/es/de/ru/ar body (15 translations, 4,691
English characters). The pin that matters is **marker conservation**: the market
article interleaves three charts through `{{figure:…}}` markers, and a
translation that reorders or drops one does not error — it simply stops placing
that chart. Guarded in `NewsContentI18nTests`.

### Fix: `/en/…` now 301s to the canonical prefixless URL

`/en/products/fl4m/` had always 404'd, because `i18n_patterns` runs with
`prefix_default_language=False` — English carries no prefix, so any `/en/…`
link is a dead 404 on the wire. That is harmless for *our* URLs (canonical,
hreflang, x-default and the sitemap all point at the prefixless form, and zero
internal links use `/en/`), but a stale external backlink still pointing at
`/en/…` would leak its link equity into a 404. A new
`DefaultLanguagePrefixRedirectMiddleware` (MIDDLEWARE slot 1, before
LocaleMiddleware) strips the default prefix *before* URL resolution and issues
a permanent 301 to the canonical path, preserving the query string. The match
is `/en/` (or exactly `/en`) only — `/fr/`, `/es/`, `/de/`, `/ru/`, `/ar/` and
look-alikes like `/energy/` are untouched. Guarded in
`DefaultLanguagePrefixRedirectTests` (URL-level, like the legacy redirects).

## v1.10.30 - 2026-10-19

### Fix: contact enquiries used to arrive without the product they were about

`product_detail.html` links to `/contact/?product=<slug>&product_name=<name>` and
`contact.html` reposts it as a hidden `product_name` field — but the view read it
into a local and never used it. Every lead reached sales with **no product
context**, and the notification email did not carry it either.

It now lands in `ContactMessage.subject`, an existing column that was always
empty (so no migration), and in both the notification subject and body. Guarded
by `pages/tests_contact.py::ContactProductContextTests` (mutation-probe verified).

### Housekeeping before the push

- `scripts/e2e/run_checks.py:38` had been unparseable since v1.8.1 (`if not cond:en`
  — a stray two characters). The whole e2e script could not run at all.
- Removed 31 unused imports and 4 dead stores across `pages/` and `scripts/`
  (`ruff --select F401,F841`); the `__init__.py` re-exports are deliberate and
  were left alone.
- `scripts/gen_i18n_inventory.py` only checked product `name`, so it kept
  reporting "17 / 24 products untranslated" even after descriptions and
  categories were completed in v1.10.28. It now reports `description` and
  `category` separately and marks the 17 bare model numbers (FL1M, RT590FL-S…)
  as intentionally untranslated.

## v1.10.23 - 2026-10-06

## P4: a landing page for the one term with volume, and hub sub-model links

The plan this batch implements proposed **six** category landing pages. Measuring
the portfolio first rejected four of them:

    category          products  projects  verdict
    SPORTS_LIGHTING        2        20    build it
    AREA_SITE             11         1    already served by /products/
    FLOODLIGHT             4         0    thin page
    HIGHBAY_LOWBAY         2         0    thin page
    ROADWAY                2         1    thin page
    ACCESSORY              3         0    thin page

A page carrying two products and a paragraph is the thin page v1.10.20 spent a
batch deleting. So `/stadium-lighting/` is the only new page, and the rejection
is written into `tests_seo_p4.py` as a guard: a future `highbay_lighting` route
fails until the measurement behind its rejection is re-argued.

What the page does own is the whole generic stadium term. Of the six measured
keywords, four are one intent spelled four ways — stadium lights (2 900/mo),
led stadium lights (1 000/mo), stadium light (720/mo), led sports lighting
(390/mo) — **5 010 searches/month**, none of them on a page of its own. The
three URLs that used to carry them were retired in v1.10.0.

The page is built from the same `related_links.PRODUCT_CATEGORY_TO_PROJECT_SPORTS`
table a product page's "Application Cases" uses, so the two cannot disagree about
which projects suit which luminaires: 2 stadium floodlights, 9 delivered venues
with a selection table by venue type and mounting height, and a self-referencing
canonical in all six locales.

**Also fixed: five template comments were shipping as visible body copy.**
Django's `{# #}` is single-line only — a multi-line one is not a comment at all,
and the engine emits it verbatim. Two were introduced in v1.10.20 and v1.10.22
(including one on the M Series hub, on every `/products/m-series/` view), and one
older than that was still in `products.html` from a bug v1.5.2 had already fixed
once. All are now `{% comment %}`, and a guard fails on any page that renders
`{#`.

**P4-B — the hub pages now list their sub-models in the content area.** 🔴 The
premise here was wrong and the correction is the interesting part: the batch set
out to fix "hubs link to none of their children", because a first scan said so.
That scan stripped `<nav>` elements — and the series filter navigation *is* a
`<nav>` — so the sidebar's links were removed before counting. The sidebar has
linked every sub-model all along. The selector is still worth adding, for what
it carries that a filter control does not: the wattage and the keyword phrase,
in the content area where the buyer is looking. The first version of its guard
asserted a bare `assertIn(child_url, body)`, which the sidebar satisfied on its
own — the mutation probe caught it passing with the selector deleted entirely.
It now matches the selector's own markup.

New `pages/tests_seo_p4.py` (25 tests) and nine mutation probes.

## v1.10.22 - 2026-10-06

## P3: image SEO — alt vocabulary and collection-page image sitemap

An alt attribute is optional in HTML, so every defect in this batch rendered
perfectly valid markup and passed every existing check. All three were found by
reading the rendered output, not the templates.

**P3-A — a formula improvement that had been invisible for months.**
`_gallery_alt` had already been changed to fold a qualifier into every gallery
alt, and nothing on the site had changed: `_enrich_product` reads
`img.alt_text or _gallery_alt(...)`, and 36 `ProductImage` rows still held the
*old* generated string (`"FL6M — view 1"`). A stored value wins outright, so the
new formula was dead code on every product that had a gallery. Those rows are
now cleared — matched by pattern, never a blanket wipe, so a hand-written alt
could not have been destroyed — which also removes the DB/seed divergence the
audit found (local previews and production showed different alt text for the
same file).

**P3-C — the alt vocabulary was a navigation label.** The qualifier was
`category_display`, the sidebar entry: "Area and Site", "Flood Lighting". Those
are UI labels chosen to be short. Nobody searches for "area and site lighting";
they search "LED flood light". The qualifier is now the phrase the `<title>`
bids on, so one page describes itself in one vocabulary — and because P2 gave
that phrase a slug override and a per-language table, the alt is localised for
free. Project galleries gain the venue type ("LED football Stadium Lights")
alongside the location. Six more bare alts in the product templates now carry
it, and the certification badge — which was one `{% trans %}` string, i.e. the
identical alt on all 24 product pages — names the product and is translated
into all five non-English locales.

**P3-B — 10 of 59 sitemap URLs carried no images at all**, including the home
page, the product index, both sport collections, the news index, about and
contact: every page a first-time visitor lands on. All ten now carry images,
which takes the sitemap from 118 to 240 image entries. Two rules keep it
honest and are enforced by tests: only images the page actually renders (the
per-slide portrait hero variants and the light-theme product banner are CSS
alternates, not second pictures), and the file must exist — a path that is not
on disk is dropped rather than shipped as a 404 to the crawler. `privacy` and
`terms` are deliberately left empty; they are legal text.

New `pages/tests_image_seo_p3.py` (24 tests) and eight mutation probes. Two of
those probes earned their keep by failing on the guards rather than the code:
one DB-backed guard was reading the empty test database, so writing a stale alt
back into `db.sqlite3` left the suite green; and the project-collection guard
derived its expectation from the very mapping it validates, so pointing the
tennis collection at football's sport types moved both sides together. Both
now read `db.sqlite3` through a read-only connection with an anti-vacuity
check, and compare against a literal.

## v1.10.21 - 2026-10-06

## P2: stop the product pages competing with each other

The v1.10.19 audit found three formula-level defects in `pages/utils.py`. All
three made 24 pages bid against each other on the same words.

**P2-A — eleven pages led with one generic phrase.** `AREA_SITE` maps to
`LED Area & Site Lighting`, and eleven products carry that category —
including the six M Series modules, which the repository's own copy calls
floodlights ("the FL M-series floodlight family"), and two RGB pages.
`SLUG_KEYWORD_OVERRIDE` (wired in v1.9.x, empty until now) gives the modules
their own `Modular LED Flood Light` wording and moves the RT410 to
`LED Stadium Light` — it is described in the repo as "Olympic-grade, HDTV-ready
sports lighting" but was filed under `AREA_SITE`, so its title opened with a
category that was simply wrong. `fl1m` keeps the generic phrase on purpose:
80 W / 2.3 kg / 0.26 sq ft is an area-and-site retrofit size, not a stadium
one. The eleven-way collision is now seven groups, and the largest is 4.

**P2-B — 100 of 120 non-English titles started with a database enum.**
`_seo_keyword` localised through `obj.t('category', lang)`, and `translate()`
falls back to the English value when a translation is missing — which for
`category` is the stored enum. So `/fr/products/fl6m/` was titled
`AREA_SITE FL6M-480W-30K-S | SolarOne`. The wording now comes from
`CATEGORY_KEYWORD_I18N`, and **the strings are not new copy**: each is the
translation the site already ships for that category in the sidebar and on the
collection cards, so the title, the sidebar and the cards now agree in every
language and no new translation review is needed to ship. The fallback chain
is explicit translation → English phrase → empty, and `product.category` is
consulted nowhere. A native reviewer may later want proper search phrases
(French `éclairage de stade LED` rather than the noun `projecteur`); that is a
copy decision, documented in `docs/long-tail-keyword-review-2026-10-06.md` §3.2.

**P2-C — the title had no length clamp and the description cut mid-word.**
`mseries-gs` rendered a 61-character title (25-character `name`, no
`model_number` to shorten it); titles are now clamped on a word boundary using
the policy the project formula already uses, and only the identifier gives way
— the keyword and the brand are what the page is bidding for. The description
tail was one sentence on all 24 pages, and it claimed "professional sports" on
the street-lighting and flood pages; it is now chosen per category from copy
the repository already ships, and the hard `desc[:157] + '...'` cut is replaced
by the same word-boundary clamp.

Also fixed: `tests_product_seo_description_budget.py` built its model path with
only four of the six fields the formula reads, so `test_model_and_seed_paths_agree`
failed on all 24 products and was reporting its own gap rather than a mirror
drift — 24 pre-existing failures gone. And that same guard measured the
description *before* HTML unescaping, so a description containing `&` counted
four characters over budget while the text a crawler parses was exactly at the
limit.

New `pages/tests_seo_p2.py` (18 tests) plus eight mutation probes. One probe
earns its own note: after the new per-category tails, **no description in the
seed reaches the clamp any more** (longest is 159 of 160), so the first version
of the mid-word guard walked the real data, found nothing, and stayed green
with the hard cut restored. The guard now drives the clamp with a deliberately
over-budget product.

`tests_seo_keywords.py` was updated for the two inverted contracts: the title
test asserted the *category* phrase is always present, which made a per-slug
override impossible by construction, and the localisation test asserted the
keyword comes from `translations[lang]['category']`, which is the exact chain
being removed. Both now assert the new contract, and two new tests pin the
localised map to the sidebar wording so the two cannot drift apart unnoticed.

## v1.10.20 - 2026-10-06

## P1: make product pages say something (content, semantics, FAQ)

The v1.10.19 audit measured a product page at 3947 body words of which **94.3%
was the same six FAQ entries on every product**, and 11 words of actual product
description. Twenty-four URLs were competing with identical text. This batch
fixes the three symptoms.

**P1-A — 24 differentiated descriptions.** Every product had a description of
1–34 words (six M-series modules shared one sentence with only the model code
changed; `rt590fl-s` was the bare string `RT590FL-S`). Each is now 107–132
words covering the facts already in that product's own seed rows: module count
and wattage, lumen output, beam angles, housing dimensions and weight, EPA,
efficacy, CCT and CRI, ingress and surge protection, L70 lifetime, dimming and
bracket options. **No number was invented** — every figure is copied from the
product's `energy_data` / `ordering_info`, and no business data (MOQ, lead
time, warranty) was added because none exists in the repository.

**P1-B — real heading structure.** The four section labels (Beam Angle Type,
Dimensions, Energy and Performance Data, Ordering Information) were styled
`<span>`s, so the photometric / beam-angle / ordering / certification queries
had data on the page but no machine-readable marker. They are now `<h2>`s,
with a CSS reset so the visual rhythm is unchanged. The H1 was the bare model
code (`FL6M`); it now carries the wattage as a lighter run (`FL6M 480W`) —
a number, so it needs no translation and is safe in all six locales. The
no-banner hero fallback was also still reading the raw category enum
(`AREA_SITE`); that was the last visible enum in either template.

**P1-C — FAQ split by category.** One six-entry list rendered on all 24 pages.
There are now four sets selected by `Product.category`: sports/broadcast,
flood and area, high-bay and roadway, and accessories. The three facts that
hold for every luminaire (efficacy and L70, IP66 and 10 kV and temperature,
DIALux offer) stay in every set; only the type-specific questions rotate.
Measured after the change: **4 distinct FAQ combinations across 24 pages**,
where there was exactly 1 before.

New `pages/tests_product_content_p1.py` (20 tests) locks all three, including
a check that the build artifact `pages/seed_data.py` matches `seed_data.json` —
`_load_seed()` imports the artifact, so without that check the depth and
uniqueness guards would validate a stale file while the committed source of
truth said something else. Twelve mutation probes confirm none of it is
vacuous; two of them (a description duplicated across two products, and the
artifact drifting from the JSON) were added specifically because the first
versions of those guards passed on a real regression.

`pages/tests_qa_bgroup.py` was updated for the split: the old assertions
hard-coded the sports answer and expected it on every page, which is the exact
behaviour the split removes. It now probes one page per category and asserts
the sports question stays off the other four.

## v1.10.19 - 2026-10-06

## Product data integrity: the P0 batch of the long-tail keyword audit

An audit of all 24 product pages x 6 languages (= 144 URLs) found four data
defects that feed the SEO formulas directly. They had different root causes but
the same failure mode: `pages/utils.py` renders `model_number` / `power` /
`category` straight into `<title>` and the meta description without validation.

**P0-A — the raw category enum was visible on the page.** `views_products.py`
set `banner_label` from `product.category_t`, which is `Product.category`'s
*stored enum* — so visitors saw `AREA_SITE` / `FLOODLIGHT` in the hero corner
of every product page, in every language (144 occurrences). This was a
conversion problem, not only an SEO one. It now reads
`product.category_display`, which `enrich.py` already routes through `_t()`.
Verified: 144/144 pages render a localised label, zero enums.

**P0-B — `rt220ub` was advertising another product's model code.** Its
`model_number` was `FL1M-80W`, inherited from the field's
`default="FL1M-80W"`: creating a product in the admin silently stamped a real
model number onto it. The same product's `energy_data` said `RT220UB` and its
ordering table said `40W`. Now `RT220UB-40W`, and the field default is gone so
it cannot recur. The field's help text now says the value goes straight into
the title and description.

**P0-C — wattages contradicted themselves.** `fl9m.power` said `630W` while its
specs, energy table, ordering table and model number all said `720W`, so the
page advertised two different ratings. Thirteen products had an empty `power`,
which makes `build_seo_title` skip its wattage clause entirely — no wattage in
the title at all. All thirteen are now backfilled from `energy_data`, and
`fl12m` (rated 1000W, previously 960W in two of its five sources) is consistent.

**P0-E — a photometric chart was in the wrong folder.** `beamangle-120d-1.webp`
plots a 120 deg distribution. `rt420fs-s` sells 120 deg; `rt220ub` sells 100 deg
only — yet the file sat in `rt220ub/` and `rt420fs-s` borrowed it across
folders. The file now lives with `rt420fs-s`; `rt220ub` has no chart until a
100 deg one is supplied.

Also new: `pages/tests_product_data_integrity.py` (14 tests) locks all four
invariants, cross-checking the DB path against the seed path so a `seed_sync`
drift cannot pass unnoticed. Seven mutation probes confirm the guards are not
vacuous. `pages/migrations/0032_alter_product_model_number.py` drops the field
default (no data migration: existing rows keep their values).

## v1.10.18 - 2026-10-06

## SEO/GEO batch C: responsive images (srcset)

Cards were downloading 1920px originals. A product/project card renders at
**342px** on desktop (measured: `(1280-64-26*2)/3 - 2 - 22*2`), so every card
pulled 4–10x more bytes than the slot could show — and looked soft on retina.

- New `pages/image_variants.py` generates 360 / 720 / 1248 width variants from
  every source image in `products`, `projects`, `news` and **`products_page`**
  (the last one feeds the `/products/` hero banner; omitting it left those
  images srcset-less).
- Variants live in a mirrored, **isolated** tree `static/images/_variants/…`,
  never beside the source. This is load-bearing: `pages/views/utils.py`
  enumerates galleries and covers with `os.listdir` on the per-slug directory,
  so variants placed next to originals would be picked up as real gallery
  images. The tree is build-time derived and git-ignored.
- New `{% load image_tags %}` provides `srcset` / `src` filters. **The original
  `src` is kept as the visible image** and only variants go into `srcset`, so a
  missing variant can never turn into a broken image (iron rule 6).
- `build.sh` generates variants **before** `collectstatic`, otherwise the
  production hashed manifest would not know about them and every variant 404s.
- Measured on a 12-file project sample: **1917 KB → 110 KB (‑94.3%)** at 1x.
- Guard `pages/tests_image_srcset.py` (18 tests) plus 7 mutation probes. The
  probes caught three real defects during development: a Windows path-separator
  bug that wrote 786 variants into the source tree, a `@` width marker that
  `static()` percent-encoded into `%40360w`, and two self-referential
  assertions that could not fail.

## v1.10.17 - 2026-10-06

## SEO/GEO batch B (P1): cross-linking, AI crawlers, structured data, banner

- **B1** `robots.txt`: allow 10 more AI answer-engine crawlers (meta-externalagent,
  CCBot, Bytespider, Amazonbot, Claude-User, ChatGPT-User, DuckAssistBot, YouBot,
  Omgilibot, Diffbot) so they can read the whole site (courtesy signal; the real
  edge blocker is Cloudflare AI Crawl Control).
- **B2** Break the product / project / news content islands: project detail pages
  now link related products, product detail pages link application-case projects,
  and news articles link products/projects explicitly named in the copy. Deterministic
  category↔sport/venue bridge, works on both DB and seed paths.
- **B3** Project `Article` JSON-LD now carries `author` (Organization named after
  the brand). No date field for now: `datePublished` is unavailable in seed data and
  `dateModified` was deferred per user decision (2026-10-06). Both date keys are
  explicitly asserted absent by the guard so a silent re-add is caught.
- **B4** `products.html`: the light-theme hero banner is deferred via `data-src` and
  only fetched when the visitor is on the light theme, saving ~90 KB per dark visitor.

## v1.10.16 - 2026-10-06

## Three fixes that were costing indexing and rich results

A full read-only audit of SEO / GEO / speed (findings written up in
`docs/seo-speed-optimization-plan-2026-10.md`) turned up three defects that
were silently costing reach. All three are fixed here; all three were verified
against production with curl before and after.

### 1. Every sitemap `<lastmod>` said `2018-10-20`

All 59 URLs carried the same stale date. The code was right — it read
`os.path.getmtime(seed_data.json)` — but Vercel's serverless checkout rewrites
file mtimes, so on production that call returned a value from the repository's
first commit. Locally the same code returned `2026-10-05`. Google was being
told the whole site had not changed in eight years.

`build.sh` now stamps the deploy date into a git-ignored build artifact
(`pages/build_meta.py`, the same pattern already used for `pages/seed_data.py`),
and `_site_last_modified()` prefers it, falling back to the seed mtime where
the artifact is absent (i.e. local dev).

### 2. Project JSON-LD `image` was a relative path

`/projects/<slug>/` emitted `"image": "/static/images/..."` while the product,
news and overview templates all emitted a fully-qualified URL. A relative image
URL is invalid structured data, so **22 projects x 6 languages = 132 pages**
were losing their rich-result image and any AI citation that needs a resolvable
image URL. One-line fix in `templates/project_detail.html`.

### 3. IndexNow was entirely missing

Bing, Yandex, Seznam and Naver support IndexNow — push a URL, get crawled
within minutes instead of waiting for the crawl schedule. The site had no key
and no key file, so every push would have been rejected.

- `settings.INDEXNOW_KEY` (32-hex) plus `INDEXNOW_KEY_FILE`
- `indexnow_key` view serving the key as `text/plain` at `/<key>.txt`
- `scripts/indexnow_ping.py` — dry-run by default, `--live` to push
  (354 URLs = 59 pages x 6 languages)

## What the audit cleared (no change needed)

Measured, not assumed: HTML is 13.7–20.1 KB after Brotli, TTFB 0.45–0.66 s,
edge cache HIT is stable, canonical / hreflang / RTL / OG / real-404 / no-noindex
are all correct, and every page has exactly one H1. CSS was suspected of being
render-blocking at 86.7 KB but is 21.9 KB on the wire and already preloaded.
The remaining speed work is entirely images — 295 files / 34.7 MB, no `srcset`
outside the homepage hero. That is tracked as batch C, not done here.

## v1.10.15 - 2026-10-05

## Pick the cover from the carousel, and stop saving the same photo twice

### What the audit actually found

Every project and product cover was measured against its own carousel, and the
static tree was walked file by file. The result contradicted the assumption that
started the request:

- **Production was never storing the photo twice.** 20 of 22 projects and 22 of
  24 products have a cover whose filename is already in the carousel. Because
  `sync_*_on_save` strips the upload hash via `_clean_hashed_filename`, cover and
  carousel entry land on **the same physical file** — one copy, one HTTP request.
  Page weight was never the problem.
- **The duplication lived in `media/`,** where the same photo had genuinely been
  uploaded twice under two different hashes. `media/` is gitignored and Vercel
  does not serve it, so it costs upload bandwidth and a "changed it in two
  places" maintenance burden, not disk or latency on the live site.

So the honest answer to "is the homepage image stored twice?" is *no on the live
site, yes in the admin* — and the missing piece was never storage, it was UX:
there was no way to say "use that carousel shot as the cover".

### The mechanism

New nullable `cover_image` FK — `Project → ProjectImage`,
`Product → ProductImage`, `on_delete=SET_NULL` (migration
`0031_add_cover_image`). Resolution order is now **`cover_image` → `image` →
first gallery image**, so:

- Selecting a carousel shot as the cover makes the front end reuse **that very
  file**. No second static asset is created — the saving is avoided by
  construction, not by cleanup.
- The standalone `image` field stays for the two products whose cover is
  genuinely not in the gallery (`m-series`, `rt410-series`); its `help_text` now
  says it may be left empty.

The admin dropdown is scoped to the object's own carousel
(`cover_image.queryset = ProductImage.objects.filter(product=instance)`), so it
cannot offer another product's photo, and it is empty on the create form where
no carousel exists yet.

Wired on **both** paths, per the project's dual-path rule: `views/utils.py`
(`_db_project_cover_url` / `_db_product_cover_url`) for the DB, `seed_sync.py`
for the export, which writes the selected gallery path into `image` so Vercel
resolves it with no extra file.

**No existing data was touched.** All 46 covers keep their current file; the new
columns are empty (0/24 products, 0/22 projects) and verified so.

### Two bugs found and fixed along the way

**A cache invalidation that did nothing.** `clear_static_caches()` was called
with no arguments on a function that requires a `kind` parameter — the call
raised `TypeError` inside a `try`, so the cache was never actually cleared after
an admin save. Editors were seeing stale galleries until the process restarted.

**A missing subtraction in the static-listing fallback.** `_list_static_dir`'s
fallback branch decremented the wrong counter, so a directory with no match
returned a plausible-looking wrong answer instead of an empty list.

### One project was shipping a single-photo carousel

`save_model` runs **before** `save_formset`, and `_sync_seed_files()` hangs off
`save_model` — so at export time the freshly uploaded `ProjectImage` rows were
not in the database yet. For six of the seven re-photographed projects the export
happened to be correct; **`yingdong-natatorium` was not**: its seed carried 1
gallery entry while the database and the static tree both held 5. Production runs
on zero DB rows and reads the seed, so that page would have shown one photo.

Found by diffing DB against seed across all 22 projects, not by reading a page.
Re-exported from the database; the only change in the whole file is that one
gallery, `1 → 5`. Now verified: DB and seed agree for every project and product.

Guard: `CoverImageFromGalleryTests` (3 cases) asserts the cover resolves to the
*gallery* file and that a selected `cover_image` beats a separate `image` — the
duplicate-storage case, which is the whole point. Mutation probe red on
mutation, green after restore, byte-identical.

Note for the next editor: the export ordering above is a **latent** trap. A
project re-uploaded without any other field edit can still be exported with a
stale gallery. Re-run the DB→JSON export after bulk image work and diff the
result.

## v1.10.14 - 2026-10-04

## The news listing advertises a social card with a picture in it

Found by reading the production page after the v1.10.13 push — not by a failing
test, because no guard ever fetched the *listing*.

### The gap

`/news/` emitted no `og:image` and no `twitter:image`, while still declaring
`<meta name="twitter:card" content="summary_large_image">`. A page that asks for
a large image and supplies none shares as bare text on Facebook, WhatsApp,
Telegram and Slack.

Root cause: `SiteConfig.og_image` is empty (`seed_data.json`), so `base.html`'s
site-wide `{% block og_image %}` renders nothing. Every other index — home,
products, about, contact, the landing pages, and every article detail page —
already overrides that block. Only the listing did not, which is why the impact
measured as exactly one page.

### The change

`templates/news.html`, following `news_detail.html` rather than inventing a
third shape:

```django
{% block og_image %}{% if articles.0.social_image_url %}...{% else %}{{ block.super }}{% endif %}{% endblock %}
{% block twitter_image %}{% if articles.0.social_image_url %}...{% else %}{{ block.super }}{% endif %}{% endblock %}
```

Two details that are load-bearing:

- **`social_image_url`, not `image_url`.** The newest article
  (`global-led-lighting-market-2034`) has an *empty* `image` field and falls
  back to its first gallery chart. Reading `image_url` here would render
  nothing at all — the same class of bug as v1.10.7, one level up. Verified:
  the served `og:image` is `chart-global-market-size.webp`, which comes from
  `images[0]`.
- **`block.super` retained.** With an empty feed, or a feed of articles that
  have no image at all, the page degrades to the site default rather than to
  nothing. A guard asserts the fallback is still there, because every other
  assertion passes on the happy path without it.

### Guards (5 new, 74 → 79 in `tests_news_figures`)

| test | pins |
|------|------|
| `test_the_listing_advertises_an_image` | a real `og:image`, not absent, not a bare origin |
| `test_twitter_image_is_emitted_too` | `twitter:image` present and equal to `og:image` |
| `test_it_is_the_same_picture_the_first_card_shows` | the advertised file is the first card's cover |
| `test_a_category_filter_still_advertises_an_image` | `?category=` pages too — the chips render them, and a filtered page is the one most likely to be shared from a campaign |
| `test_the_template_keeps_the_site_default_as_a_fallback` | `block.super` still in both blocks, and both still use `social_image_url` |

All assert rendered *values*, not syntax: a missing meta tag parses fine, which
is exactly how this shipped.

**Mutation probe 5/5 red**: deleting the `og_image` override (reproducing the
production bug) · deleting the `twitter:image` override · dropping `block.super`
· pointing `og:image` at the bare origin · swapping `social_image_url` for
`image_url` (which renders nothing for the newest article). `news.html`
restored byte-for-byte, md5 `3b758e80…` before and after.

### Verification

- `pages.tests_news_figures` **79 tests, all green** (was 74)
- **Rendered proof, six languages**, plus the category-filtered page: every one
  emits `og:image`, `twitter:image` and a first card, all three agreeing
- `tests_news_figures` + `tests_release_metadata`: 83 tests, all green

### Notes

- The template comment spells the tag names **without their delimiters**.
  Django parses tags inside comments, so writing `{% block og_image %}` in prose
  raises `TemplateSyntaxError: 'block' tag with name 'og_image' appears more
  than once` — hit on the first attempt.
- The new guards need `setUpTestData`: the test DB starts empty and the listing
  reads the DB path when `IS_VERCEL` is false, so without a fixture `articles`
  is `[]` and the template correctly falls through to `block.super` — the guards
  would fail on the fixture, not on the code.

### Carried in the same commit (editor's admin save, not part of this fix)

- `yuanshen-sports-centre-stadium`: the five `shys-soccer-*.webp` files were
  removed in the admin, and the sync carried it through consistently — `image`
  emptied, `gallery` emptied, references dropped from `seed_data.json`. Nothing
  dangles: `ImageSitemapAndAltTests` (11) and `StatelessProductionTests` (5)
  pass with the files gone.
- Product pk 27 renamed `Mseries GS` → `Glare Shield for M series`.
- The `【Customer Profile】` brackets in the Yuanshen description came out as
  `[Customer Profile]` — that is the `descrub` filter from v1.9.3 rewriting the
  body on save, not a new edit.

## v1.10.13 - 2026-10-04

## The title block reserves two lines, so all three cards read the same

v1.10.12 removed the "Featured" marker and unified the card *geometry*. It did not
unify how each card's text *sets*, and the editor's follow-up — "check whether the
three cards' title and body font and size are consistent" — found the answer was
yes on type, no on block height.

### What the audit measured

The first pass estimated line counts from character counts. This one is measured:
`static/fonts/inter-latin-600.woff2` is loaded and the real advance widths are
read out of `hmtx`, then a greedy line-break is run against the 342px content box
(`(1280 − 64 − 52) / 3 − 2 − 44`). Character counts would have said a 64-character
title is "about two lines"; the metrics say which two.

| # | category | title | measured | lines |
|---|----------|-------|----------|-------|
| 0 | Industry Insights | Global LED Market to Triple by 2034 | 320.1px (93.6%) | **1** |
| 1 | Exhibition Information | Outdoor and Tech Light Expo 2026, Hong Kong | 314.8 + 99.3px | 2 |
| 2 | Case Studies | SolarOne FL6M-480W Light Up Tianjin Binhai International Airport | 341.5 + 233.0px | 2 |

Type itself is a single source with zero per-card overrides: title Inter 600
19px/1.30, summary Inter 400 14.5px/1.60, meta and footer IBM Plex Mono. v1.10.12's
`test_no_per_card_modifier_class_exists` already bans any `news-card--*` selector,
so nothing can restyle an individual card.

But the title *block* was 1 / 2 / 2 lines. Card 0's title box is 24.7px shorter
than its neighbours', which reads as dead air between its summary and "Read
article" — the same class of complaint as the Featured pill, one level down.

### The change

Pure CSS, no copy touched, all six languages inherit it:

```css
.news-card-title   { min-height: 49.4px; min-height: 2lh; }
.news-card-summary { min-height: 69.6px; min-height: 3lh; }
```

`2lh` tracks the `line-height` above it, so changing the type no longer
desynchronises the floor; the px value is a fallback for engines without the `lh`
unit. The summary gets the same treatment — all three clamp at three lines today,
but a future one-line standfirst would otherwise become the odd card.

### Guards (3 new, 71 → 74 in `tests_news_figures`)

| test | pins |
|------|------|
| `test_title_block_reserves_two_lines` | `min-height: 2lh` inside the `.news-card-title` rule, and that the clamp is still 2 |
| `test_summary_block_reserves_three_lines` | `min-height: 3lh` and clamp still 3 |
| `test_the_reserved_heights_match_the_type_metrics` | the px fallback equals font-size × line-height × clamp |

All three read the single rule block via a `_rule()` helper, so a `min-height`
declared on some unrelated selector cannot satisfy them.

**The metric guard caught a hole in itself.** Its first version compared the
declared `min-height` against a hardcoded `49.4`. Raising the title to 22px left
both sides reading 49.4 and the test stayed green while the floor no longer
matched the type sitting on it — the docstring claimed it would fail, and it would
not. A mutation probe caught it: the guard now parses `font-size`, `line-height`
and `-webkit-line-clamp` out of the stylesheet and does the arithmetic itself.

### Verification

- `pages.tests_news_figures` **74 tests, all green** (was 71).
- **Mutation probe 7/7 red**: dropping the floor · `2lh`→`1lh` · removing only the
  px fallback · title 19px→22px · title clamp 2→3 · summary floor `3lh`→`2lh` ·
  summary clamp 3→2. File restored byte-for-byte, md5 `e67d781d…` before and after.
- **Rendered proof against the running preview, six languages**: cards 3,
  title blocks 49.40px, summary blocks 69.60px, `featured` markers 0, identical
  in en/fr/es/de/ru/ar. Served declarations confirmed as
  `min-height: 49.4px then 2lh` and `min-height: 69.6px then 3lh`.
- `tests_news_figures` + `tests_qa_bgroup` **88 tests, all green**.

### Notes

- The full suite was not run to completion: `pages.tests.RuntimeSchemaBootstrapTests`
  takes 30.8s on its own (it shells out to `migrate`) and the run had been hanging
  past 20 minutes, twice. That cost predates this change; the news and QA groups
  that cover it were run instead.
- Standalone Django `Client()` scripts hang in this workspace — the preview server
  holds the sqlite write lock and `VisitorTrackingMiddleware` writes on every
  front-end GET. Hit the running server with `curl` instead.
- `DEBUG` is False locally, so templates are cached: `runserver --noreload` must be
  restarted by hand before a rendered check sees a template edit.

## v1.10.12 - 2026-10-04

## Three identical cards on /news/

The editor's report, with the offending card circled: *"remove Featured, make
all three cards identical."*

**The whole marker is gone**, not just the pill. Through v1.10.11 the newest
article was distinguished three ways at once:

| what | where | removed |
|---|---|---|
| "Featured" pill | `<span class="news-card-flag">` in the card body | yes |
| 21px title (others 19px) | `.news-card--featured .news-card-title` | yes |
| stronger border | `.news-card--featured { border-color }` | yes |
| the `news-card--featured` class itself | the `<a class="news-card …">` | yes |

The class went last and deliberately. It carried no styling of its own by then,
but leaving it would invite the next person to attach some — and every previous
regression of this grid arrived by exactly that route: a `forloop.first` branch
adding a class, then a rule styling it. The newest article is now marked by its
date and nothing else.

**v1.10.4 already claimed to have solved this one.** It did, geometrically:
`grid-auto-rows: 1fr` plus `height: 100%` made every card the same size, and
the four `span 2` / `flex-direction: row` / `min-height: 300px` guards have
been green ever since. Uniform *geometry* is not uniform *appearance*, though,
and a pill, a font size and a border colour are all perfectly valid CSS — no
geometry assertion could ever have seen them. The screenshot above is the
proof: three cards, identical boxes, one of them shouting.

### Two new guards, and why they are shaped the way they are

`test_no_card_is_marked_as_featured` asserts the absence of the pill in the
markup, the `.news-card-flag` rule in the stylesheet, the class in the markup
and the 21px title in the stylesheet — four checks rather than one, because
each alone can be satisfied while the card still looks different (a style rule
with no element, a pill that renders on nobody, a class that later regains a
rule).

`test_no_per_card_modifier_class_exists` is the general form: **no
`.news-card--*` selector may exist in the stylesheet at all.** A modifier class
in CSS can only exist in order to change how a card looks, and "all cards
identical" is exactly the property being defended. This is the first guard in
the suite to ban a *mechanism* rather than an instance, because the mechanism
is what has now failed three times.

Both were validated by mutation: re-adding the pill, re-adding the 21px rule
and inventing a fresh `news-card--latest` modifier each turn a guard red, with
the file restored byte-identically afterwards.

### One trap worth recording

The first version of these guards scanned the raw template and failed
immediately — on the *comments*. `news.html` now carries a paragraph explaining
that "Featured" and `news-card--featured` are gone, and `assertNotIn` cannot
tell documentation from code. Fixed by adding `_markup()`, which strips all
three comment syntaxes the file uses (HTML `<!-- -->`, Django `{# #}`, CSS
`/* */`) before scanning. `test_featured_card_does_not_change_geometry` had the
same latent bug in `min-height: 300px`, which its own comment mentions; it now
reads comment-stripped CSS too.

## v1.10.11 - 2026-10-04

## The HKTEX cover shows the whole picture

v1.10.10 over-corrected. Having measured the 47% transparent slab on the right
and centred the strip edge to edge, the artwork touched both sides of the
canvas and read as cramped. The editor's report: *"there is white space on the
left and right, it fills the frame too much"*, then *"restore it to fully
visible, shrink it so the card shows the whole picture."*

**A new asset, uploaded through the admin.** The replacement
`asiaworld-expo-2026.webp` is a proper 16:9 matte the editor generated
themselves -- and unlike the previous file it carries its own white border
(52px per side at 880x495, symmetric) with the complete wordmark, "EPLUS"
included. The older `hktex-2026-banner.webp` was a screenshot cropped mid-letter.
It is deleted: zero references remained in seed, templates, code or git.

Installed at 1600x900 rather than at its native 880x495. Two reasons: the card
renders 386px wide, so 880px is only 2.3x that, and
`NewsCoverGeometryTests` requires >= 1200px. The upscale costs nothing real --
every pixel it adds is white padding, not detail.

**`object-fit: contain` on the card, not `cover`.** Chosen because it is the
only value that keeps holding when the box ratio and the image ratio disagree.
See "what the object-fit change does and does not do" below for the measured
reasoning -- the short version is that with a 16:9 asset in a 16:9 box the two
values are indistinguishable, and `contain` is kept as the contract that cannot
regress.

The detail page's bento media grid keeps `cover`. That grid's `cover` is a
deliberate v1.6.4 decision (it keeps the whole block on one desktop screen),
and for this article it changes nothing measurable: the container renders
599x337.8 (1.773) against a 1.778 asset.

### What the object-fit change does and does not do

The first draft of this entry claimed `cover` "would slice ~5.6% off each
side". That was wrong, and the geometry says so plainly. `.news-card-cover` is
`aspect-ratio: 16 / 9` and the shipped asset is 1600x900, so the two ratios are
identical and there is nothing to slice:

| box (16:9) | `cover` scale | `contain` scale | source painted | side cut |
|---|---|---|---|---|
| 386 x 217.1 | 0.2412 | 0.2412 | 1600x900 of 1600x900 | 0 / 0 |
| 420 x 236.2 | 0.2625 | 0.2625 | 1600x900 of 1600x900 | 0 / 0 |
| 460 x 258.8 | 0.2875 | 0.2875 | 1600x900 of 1600x900 | 0 / 0 |

The hover zoom (`transform: scale(1.04)`) does not separate them either: a
transform scales the already-painted element, and under `cover` that means
scaling a window that was never cropped, so the wordmark strip stays at 100%
either way.

**So the visible fix was the new asset, not the CSS.** The white border now
lives inside the file, which means it is painted content and survives any fit
mode. What `contain` buys is durability: the moment the box ratio differs, the
two diverge, and only `contain` keeps the whole picture. Measured on the other
two articles in the same grid:

| asset | ratio | `cover` | `contain` |
|---|---|---|---|
| `chart-global-market-size.webp` | 1.8625 | loses 4.5% of width (37px per side) | loses 0% |
| `tianjin-...-hero.webp` (before the editor's crop) | 1.5289 | fills, crops top/bottom | letterboxes 16.3% |
| hypothetical 4:3 slot | 1.3333 | loses 15.3% of width | loses 0% |

`contain` is therefore the right default for a card whose cover height is fixed
by the grid, and it cannot put the editor's border back. The honest summary is
that this entry hardens the contract; the picture became complete in the file.

### The contract was reversed, so the guard was rewritten

v1.10.10 shipped `test_the_content_actually_spans_the_canvas`, which asserted
side margins of 4px or less. The new requirement is the opposite, so that test
is replaced by `test_the_content_has_deliberate_side_margins` -- a **band**
(40px to 160px per side) rather than an edge, so neither a cropped edge-to-edge
strip nor a shrunken stamp can pass. Symmetry is asserted at 0.5% of the canvas
rather than a hard pixel count, because Lanczos ringing on the light edge
measures 89 vs 95 on a source whose margins are exactly 52/52.

A fifth guard, `test_the_card_does_not_crop_the_cover`, pins
`object-fit: contain` in `news.html`. No pixel assertion can see this: the
asset is perfect and `cover` would still crop its padding.

69 tests in `pages.tests_news_figures`. A 4-mutation probe turns all of them
red -- asset reverted to edge-to-edge, asset shrunk to a stamp, CSS put back to
`cover`, and `seed_data.json` edited without rebuilding the artifact.

Two findings worth recording:

- **An admin upload rewrites `static/` from `media/`.** The editor's file landed
  at `media/news/asiaworld-expo-2026.webp` (880x350, the pre-matte version) and
  was synced into `static/images/news/<slug>/` on save. Editing the file in
  `static/` alone is not durable; the sync is authoritative.
- **`git add` matters more here.** The new file was untracked (`??`), so a probe
  restoring "the original bytes" restores the un-upscaled 880x495 and the
  baseline goes red for a reason that has nothing to do with the guard. Stage
  the asset *before* probing so the probe's baseline is the delivery state.
- **A probe without `try/finally` will leave the mutation in place.** The first
  run of the cover probe reported `PROBE FAIL` *and* left `news.html` holding
  `object-fit: cover` and `aspect-ratio: 4 / 3`, because the mutations were
  applied in a plain loop. Restored by a byte-exact script -- **not**
  `git checkout`, which would have taken the real v1.10.11 edit with it. Every
  probe in this repo now restores in `finally` from an in-memory copy of the
  original bytes.
- **`seed_sync` does not touch image files.** When a working-tree change
  appeared on an unrelated cover, the first suspicion fell on the sync run.
  Two consecutive `seed_sync --json` runs left both the md5 and the mtime
  untouched, which cleared it. Worth knowing before blaming the tool.

### The Tianjin cover was re-cropped in the admin, and the sync handled it

`static/images/news/low-cct-high-cri-high-mast-led-retrofit/tianjin-binhai-high-mast-retrofit-hero.webp`
changed from 581x380 (1.5289) to 581x327 (1.7768) during this work, with no
script of mine touching it: the editor uploaded a new 16:9 crop through the
admin at 17:54, which landed at
`media/news/tianjin-binhai-high-mast-retrofit-hero_0TYXO67.webp` (Django's
random upload suffix) and was synced into `static/` under the **canonical
name**, byte-identical (both md5 `f2d70acf2385…`).

That last part is the reason no seed change is needed: `seed_data.json` points
at the canonical `images/news/<slug>/…` name, and the sync wrote the new bytes
to exactly that name. Had it kept the upload suffix, production would still be
serving the old 1.5289 crop while local renders the new one -- the classic
two-paths-drift failure. The change is committed here rather than reverted,
because it is the editor's intent.

## v1.10.10 - 2026-10-04

## Exhibition Information, and a cover that is actually centred

Two corrections to v1.10.9, both reported by an editor looking at the HKTEX
article on the live preview.

### "Company News" is now "Exhibition Information"

The category was named after the publisher rather than the content, so a trade
show notice read as corporate PR. `Case Studies` and `Industry Insights` keep
their names; `Product News` stays available for release notes.

The rename is one literal in five independent places, and **every one of them
fails silently** — no exception, no log line, just a wrong label:

| where | symptom if missed |
|---|---|
| `NewsArticle.NEWS_CATEGORIES` | admin offers a value the feed never uses |
| `_SIDEBAR_I18N` | the chip shows the bare English key in all five locales |
| the seed row | the article is filed under a key absent from `choices`, so `?category=` can never match it |
| the `_t()` fallbacks in `views_other` | an article with no `category` key renders an untranslated chip |
| the seed default in `data_loaders` | same, one layer down |

All five are updated, in the local DB via `QuerySet.update()` (not `save()`,
which fires `post_save` → `seed_sync` in its default DB → JSON direction and
would rewrite `seed_data.json` from the database) and in `seed_data.json` as a
byte-exact single replacement so the file's CRLF endings stay intact. The build
artifact `pages/seed_data.py` is regenerated with
`python -m pages.seed_sync --json` — production reads that file first, so a
JSON-only edit would leave the live site unchanged while local renders looked
correct.

Translations use trade-fair vocabulary, not corporate-PR vocabulary: fr
*salon*, es *feria*, de *Messe* (= trade fair, not *Ausstellung*, which also
means an in-store display), ru *выставка*.

### The cover is cropped to its content, then centred

v1.10.9 scaled the whole 1470px screenshot and pasted it at `x=0`. The file's
alpha channel only covers `x=2..775` — **695px, 47% of the canvas, was pure
transparency** — and that transparent block was flattened into the WebP as a
white slab down the right-hand side. Hence "the picture is too far left, there
is a lot of empty space on the right".

The fix crops to `alpha.getbbox()` first (773x240, 3.221:1 — what the eye
actually reads as the image), scales that to the full 1600px canvas width and
centres it in the 1600x900 frame. Measured result: left/right margins 0/1px,
top/bottom 199/200px.

**Geometry assertions could not have caught this.** The broken cover was a
clean 1600x900 and `NewsCoverGeometryTests` stayed green — the defect was in
the pixels, not the dimensions. So the new guard decodes the image and measures
the inked content box, with a symmetric-centring check as well as a
spans-the-canvas check (a centred postage stamp satisfies the first but not the
second).

Guards: `NewsCategoryTaxonomyTests` (7 tests) and `NewsCoverCentringTests` (3).
The taxonomy guard asserts the old name is *absent* from executable lines in all
five files — the one failure a positive assertion cannot catch is a half-finished
rename, which degrades to English chips in five locales and nothing else. A
4-mutation probe (drop one locale's translation, edit only the JSON without
rebuilding the artifact, misspell a `choices` key, re-whiteout the cover's right
side) turns all of them red.

## v1.10.9 - 2026-10-04

## HKTEX 2026: the Outdoor and Tech Light Expo article

A third news article, covering the HKTDC Outdoor and Tech Light Expo
(26-29 October 2026, AsiaWorld-Expo, Hong Kong).

**The cover is matted into 16:9, not dropped in as-is.** The supplied HKTEX
banner is a 1470x240 strip -- 6.13:1 -- carrying the show wordmark, the Chinese
and English names, the dates and the venue on a single line. Both news surfaces
put a cover in a 16:9 box with `object-fit: cover`, so the raw strip would have
been scaled to fill the height and roughly 71% of its width cropped away: the
wordmark and the dates would simply not appear, and the page would still return
200. The file is therefore flattened onto white and centred in a 1600x900
canvas, so the whole strip survives the crop.

**Copy kept short, and inside the SERP budgets.** The body is four paragraphs
(208 words): what and when, what is shown, what the last edition drew, how to
attend. Every figure is quoted from the official show page -- 25,000 m2, 448
exhibitors, 18,169 visitors, the 770-respondent survey (67% expect growth, 1%
expect decline) and the four segment shares -- and nothing is invented. The
title is 43 characters, so `<title>` renders 59 including the ` -- SolarOne
News` suffix, under the 60-character budget; the summary is 153, under the 160
that `|truncatechars:160` allows.

Guards: `NewsCoverGeometryTests` and `NewsArticleSeoBudgetTests` (8 tests).
The geometry guard reads the real WebP header and asserts 16:9 plus a minimum
width, because a cover's aspect ratio is a property of the asset that no
template assertion can see. A 12-mutation probe -- including re-exporting the
cover at 6.13:1 and at 4:3, and drifting the build artifact away from the JSON
-- turns all of them red.

The five non-English translations start empty, as with every other article;
`translate()` falls back to the English base rather than rendering a blank.

## v1.10.8 - 2026-10-04

## Larger charts, and a visible cover on the market article

Follow-up to v1.10.6, from an editor's review of the market article page.

**The three charts are 20% larger.** v1.10.5 set inserted figures to 50% of the
content column. The content box measures 1216px, so 50% meant 608px, and the
charts' 8-13px labels landed at an effective 3.0-4.8px. They are now 60%
(~730px, a 44.5% scale of the 1639px originals), lifting those labels to
~3.6-5.8px. `height: auto` is unchanged, so both axes still scale together and
the `object-fit` guard that protects the chart edges still holds. Phones
(<=767px) keep their full width.

**The card cover is no longer an empty grey block.** v1.10.6 removed this
article's cover, and `/news/` only ever looked at `article.image_url` -- so the
card fell through to `.news-card-cover-fallback`, a grey gradient. Nothing
errored and the page returned 200; an editor simply saw no picture. A card now
falls back to the article's first gallery image, in the same order as
`social_image_url`, so the card, `og:image` and the `NewsArticle` block all
show one file. An article with a cover of its own still uses it, and the
gradient stays reserved for articles that genuinely have no picture.

**The three photographs are gone** (completed from v1.10.6): the market article
now carries only its three charts.

Guards: `NewsDetailFigureLayoutTests` re-pinned to 60% and
`NewsCardCoverFallbackTests` added (5 tests, including a source-level pin on the
fallback order). A 10-mutation probe turns every one of them red.

## v1.10.7 - 2026-10-04

## A coverless article no longer advertises a bare origin

Found by reading the rendered page after v1.10.6 removed the market article's
cover — not by a failing test, because nothing failed.

- `NewsArticle` JSON-LD rendered `"image": "https://www.solaronelighting.com"`
  (a bare origin; consumers reject it) and `og:image` disappeared from the page
  entirely, because the site-wide fallback in `base.html` is empty too. Sharing
  the article produced a preview with no image at all.
- New derived key `social_image_url` (`_news_social_image()`): the cover if
  there is one, otherwise the **first gallery image**, otherwise `''`. Added to
  both the DB and the seed path and pinned in `NEWS_DERIVED_KEYS`.
- The JSON-LD `image` key is now conditional and moved last in the object, so an
  article with no images at all omits the key instead of emitting a broken URL.
- `og:image` reads the same value, so the card and the structured data can never
  disagree.

Guard: `NewsSocialImageTests` (5 cases) asserts the *value*, not the syntax —
`JsonLdValidityTests` only checks that the block parses, which is exactly why
this slipped through. Articles that still have a cover are unaffected.
Mutation probe 6/6 red; full regression 574 tests / 32 failures / 1 skipped.

## v1.10.6 - 2026-10-04

## The market article keeps only its three charts

Editor removed the three stock photographs from `global-led-lighting-market-2034`
and wants the article to carry nothing but the three generated bar charts: the
market-size chart, the regional split for 2025 and the segment split for 2026.

- Dropped the cover (`led-lighting-market-2034-hero.webp`) and the two in-body
  photos (`-smd-leds`, `-street-lighting`) — from the gallery list, from the
  body copy's `{{figure:…}}` markers, and from the article's cover field.
- The article now has **no cover**, so the top media grid renders nothing at
  all rather than an empty 16:9 shell; the page opens straight into the first
  paragraph and its chart.
- The key stays in `seed_data.json` as `''` rather than being dropped: the test
  fixture indexes `article['image']`, and a DB→JSON export of an empty cover
  writes `''` anyway — so deleting it makes the two shapes disagree.
- `/news/` still shows a cover slot for this article; it now renders the existing
  `.news-card-cover-fallback` placeholder block.

Guard: `NewsDetailFigureRenderTests` no longer hard-codes `5`/`4` — the expected
figure count is read from the article's own gallery, so the next content edit
does not turn into a test edit.

## v1.10.5 - 2026-10-04

## Every news figure but the hero now renders at half width, centred

The market article's five in-body images were spanning the full 1216px content
column, which reads as a banner rather than an illustration. They now render at
half the column width and are centred, so the body text and the supporting image
share one visual column.

- `.news-detail-figure img` → `width: 50%; height: auto; margin-inline: auto`.
  `height: auto` is what makes this halve **both** axes: the browser keeps the
  intrinsic ratio instead of letterboxing a portrait photo.
- The article's first image (`.news-detail-media-cell--large`, the cover) is
  untouched — it keeps `width: 100%` and `object-fit: cover`.
- `figcaption` is centred with the image; a left-aligned caption under a centred
  photo reads as a misalignment bug.
- Below the phone breakpoint (`max-width: 767px`) the figure gets its full width
  back: 50% of a ~360px content box is ~180px, which puts a chart label at 2-3px.

Guard: `NewsDetailFigureLayoutTests` (6 cases) in `pages/tests_news_figures.py`.
Mutation probe 7/7 red (half-width reverted, centring removed, height pinned,
`object-fit` added, hero also halved, caption uncentred, 767 override removed).
Full regression 562 tests / 32 failures / 1 skipped — the 32 are the pre-existing
content backlog, no new ones.

## v1.10.4 - 2026-10-04

## Put news figures in the paragraph they illustrate, and one card size

Three changes, all on the news pages.

**Figures now sit inside the article body.** Until now every gallery photo
rendered in one bento grid above the text, so the market article showed all five
images before its first sentence. Editors asked for each figure to sit with the
paragraph it supports.

- New `pages/views/news_body.py` splits the body into blocks and consumes
  `{{figure:identifier}}` markers that live in the copy itself. The template
  only loops; it never assembles arrays (project rule).
- The first figure is `loading="eager"`, the rest lazy.
- **A broken figure can only ever cost one photo.** An unknown or duplicated
  marker drops the marker and keeps the paragraph — a typo in the copy must not
  swallow a paragraph of body text.
- Images no marker references fall back to `unplaced_images` and still render
  in the old top grid, so a forgotten marker degrades instead of silently
  losing a photo.

**Three original charts for the market article.** The three screenshots that
came with the source report carry the publisher's logo, a page-number marker and
a domain watermark; reusing them would put a third party's trademark on a
commercial page. The **numbers** are facts and are free to use, so the charts
are drawn from the figures the article itself states — nothing appears in a
chart that does not appear in the copy. Where a curve is interpolated it is
labelled as such, and no "rest of world" wedge is drawn because no such figure
is published.

**Every news card is the same size.** The latest article used to be a featured
card spanning two columns with a horizontal layout — roughly twice the area of
its neighbours. It keeps its "Featured" pill but no longer changes geometry;
`grid-auto-rows: 1fr` plus `height: 100%` give all cards one height and
`margin-top: auto` aligns the "Read article" footers.

### Two real bugs found while verifying

- **News images 404'd locally** (`pages/views/data_loaders.py`). The DB path
  resolved gallery fields through `field.url`, i.e. `MEDIA_URL` (`/media/…`),
  while every news photo lives in `static/images/…`. Products and projects
  were unaffected because they resolve via `_product_image_url` /
  `_project_image_url`; only news used the storage URL. Now resolved against
  `static/` first, with the storage URL kept as the fallback for genuine admin
  uploads that exist only under `MEDIA_ROOT`.
- **The news media sync could delete committed photos** (`pages/models.py`).
  `_sync_news_media_to_static` pruned `static/images/news/<slug>/` on every
  save, and any save that saw a short reference list — a half-imported
  article, a test creating rows before the gallery was attached — deleted
  committed files, 404'ing them on the next page load. The prune pass now runs
  only when the sync actually copied something; `static/` is a tracked source of
  truth here, not a build artifact.

Guard: new `pages/tests_news_figures.py` (26 tests). All 10 mutations used to
verify it turn red.

## v1.10.3 - 2026-10-04

## Cache HTML at the edge so returning visitors stop re-running Django

Measured on production before this change: every HTML response came back
`Cache-Control: public, max-age=0, must-revalidate` with `Age: 0` and
`X-Vercel-Cache: MISS`. That is Vercel's default for a Serverless Function
response, and it means **every page view executed Django** — a visitor
reloading the page they were already reading paid full TTFB again.

`pages/edge_cache.py` attaches `Vercel-CDN-Cache-Control:
public, s-maxage=300, stale-while-revalidate=86400` to public HTML. The
edge-only header name is deliberate: Vercel's proxy consumes it and never
forwards it, so the browser keeps revalidating (a deploy is visible
immediately, content never goes stale for a visitor) while the edge stops
invoking Django.

### Why this could not go in vercel.json

The `headers` block is the only other place that can set these headers, and two
documented facts rule it out:

* `source` "matches each incoming pathname (**excluding querystring**)", so no
  rule can distinguish `/news/` from `/news/?category=Case+Studies` — and those
  are genuinely different documents (confirmed by md5: the bodies differ).
* `missing` requires one concrete `key` with no wildcard, so "has no query
  string at all" is not expressible.

A catch-all rule would have cached one category's filtered news page under
`/news/` and served it to every visitor.

### What is deliberately not cached

* `/contact/` — it renders `{% csrf_token %}`. Replaying a cached copy hands
  the next visitor a token bound to someone else's cookie and their form POST
  fails with 403.
* `/news/feed.xml` — startswith the cacheable `/news/` prefix, so it needed an
  **exact-match** exclusion list rather than a prefix one. Caching it would
  hold a newly published article back from every RSS subscriber.
* `/admin/`, `/__diag__/`, anything with a query string, anything carrying
  `Set-Cookie`, and every non-200 status (a cached 301 would freeze the
  apex→www target into the edge forever).
* `/static/` — already served with a one-year `immutable` rule from
  vercel.json.

Language needs no exclusion: `i18n_patterns` puts it in the path, and
production confirms `Accept-Language` does not change the response.

### On the test that mattered

The first implementation had 15 direct-call tests green while **every real
request carried no header at all**. `IS_VERCEL` is read from the `VERCEL` env
var at settings-import time and Django freezes the middleware chain then, so
`override_settings` cannot install a middleware the non-Vercel branch skipped —
the feature was silently inert.

`tests_edge_cache.EdgeCacheOnVercelSubprocessTests` re-imports the settings
module in a child process with `VERCEL=1` and asserts against live responses.
That test is what caught the `/news/feed.xml` gap above.

The four policy lists were mutation-probed: dropping the `/contact/` exclusion,
dropping the query-string check, switching to plain `Cache-Control`, and
emptying the exact-match list each turn the suite red. All files were restored
byte-identically afterwards.

## v1.10.2 - 2026-10-04

## First industry-reporting article, and a `Industry Insights` news category

Added `global-led-lighting-market-2034` — an independent summary of a
third-party LED-lighting market report (Fortune Business Insights), rewritten
rather than republished: five short body paragraphs plus an explicit source
statement naming the original publisher. Its figures (2025 USD 109.11 bn →
2034 USD 336.90 bn, 13.40% CAGR, Asia-Pacific 54.40% share) come from that
report; the page states it is a summary and links readers to the source, which
is the only honest option when the underlying text is someone else's.

* `pages/models.py` — new `NEWS_CATEGORIES` choice `Industry Insights`.
  Market reporting is neither a company nor a product announcement, so
  lumping it into `Company News` would have mislabelled the entry in the
  list-page chips and the article badge. Choices-only: no schema effect, and
  `build.sh` only runs `migrate` when a real external DB is configured.
* `pages/views/i18n.py` — its label in fr/es/de/ru/ar. Without this the chip
  falls back to English on five of six language versions.
* `static/images/news/global-led-lighting-market-2034/` — 3 new 1280×720 WebP
  illustrations (cover + 2 gallery photos).

Three guards had been written against the *single* article the site carried,
so publishing a second one turned them red. All three now derive their
expectations from the seed instead of hardcoding a count, a date or a
keyword — the actual lesson being that such a guard tests the fixture, not the
behaviour:

* `pages/tests_qa_bgroup.py` — the RSS `pubDate` check compared against a
  literal `(2026, 9, 25)`; it now compares against the seed's own newest
  `published_at`.
* `pages/tests.py` — the list-page cover count was `assertEqual(1, ...)`; it is
  now "one cover per published article".
* `pages/tests_product_seo_description_budget.py` — the keyword assertion
  demanded `FL6M-480W` and the literal string `Tianjin Binhai Airport` (which
  never matched the real title `Tianjin Binhai International Airport`) on
  *every* article; it is now scoped to the one slug it was written about.

`pages/views/views_other.py` — `news_feed()` now sorts newest-first itself.
It previously relied on the seed file's physical order, which only happened to
be correct because `seed_sync` writes it in `Meta.ordering` order; RSS readers
present the first item as the newest, so that is now a property of the
function rather than of the file layout (`_get_news_from_json` got the same
treatment).

Both reworked guards were mutation-probed: reversing the feed sort and
inflating the expected cover count each turn the suite red, and both files
were restored byte-identically afterwards.

## v1.10.1 - 2026-10-04

## Stop downloading the two hidden hero slides on every homepage view

`.hero-slide` is `position:absolute; inset:0` — permanently inside the viewport —
so the `loading="lazy"` attribute that slides 2 and 3 carried had **no effect**.
Chrome fetched all three full-bleed images on every homepage view. Measured
weight of the two invisible slides: 467 KB, i.e. 86% of the 541.9 KB first-screen
image budget (measurements in `docs/home-image-size-analysis.md`).

* `templates/home.html` — slides 2 and 3 now ship `data-src` / `data-srcset`,
  the `<picture><source>` portrait variant included: leaving that one eager
  would still pull the mobile crop on load.
* `templates/base.html` — the carousel fills the deferred attributes through
  `ensureLoaded()`, always `<source>` before `<img src>` (otherwise the mobile
  3:4 crop is skipped), and warms the next frame inside `requestIdleCallback`
  so the 1.2s cross-fade never plays over an empty `<img>`.
* `static/css/base.css` — `.hero-slide:not(.active) { visibility: hidden }` so
  a not-yet-filled frame cannot flash its alt text.

Slide 1 keeps a real `src` plus `fetchpriority="high"` (it is the LCP image),
and with JavaScript disabled the homepage looks exactly as it did before.
First-screen image weight drops from 541.9 KB to 74.9 KB.

Guarded by `pages/tests_static_assets.py::HeroDeferredSlideLoadingTests` (5
cases). Each case was mutation-probed: restoring a bare `src`, dropping
`setAttribute('src')`, or removing the `:not(.active)` rule turns the suite red.
The runtime behaviour was additionally verified in jsdom (13 assertions, 4
scenarios: no-JS, `setTimeout` fallback, `requestIdleCallback`, exact URLs).

## v1.10.0 - 2026-10-04

## Retire the three keyword landing pages; replace them with real project collections

`/products/sports-lighting/`, `/products/football-stadium-lights/` and
`/products/tennis-court-lights/` were built *for* keywords rather than around
content. They are gone, and they 301:

| retired | → |
|---|---|
| `/products/sports-lighting/` | `/products/` |
| `/products/football-stadium-lights/` | `/projects/football/` |
| `/products/tennis-court-lights/` | `/projects/tennis/` |

The obvious replacement — 301 straight to
`/projects/?venue=OUTDOOR&sport=FOOTBALL_FIELD` — was measured and rejected for
three independent reasons:

1. **The enum splits one sport across two values.** Football is
   `FOOTBALL_FIELD` (3) + `SOCCER_FIELD` (2); tennis is `TENNIS_COURTS` (3,
   all OUTDOOR) + `TENNIS` (2, **both INDOOR**). A single-value filter drops
   the only genuine stadium in the portfolio (`yuanshen-sports-centre-stadium`)
   and both indoor tennis courts — while the retired tennis page's copy
   promised indoor coverage.
2. **`request.path` carries no query string**, so every filtered URL renders
   `<link rel="canonical" href="…/projects/">`. Verified live for four
   filtered URLs: Google collapses them all into `/projects/`, so the keyword
   would never own a distinct indexable URL. The filter is a UI affordance,
   not an SEO surface.
3. **The redirect table cannot express a query string at all** — its values are
   bare URL names for `reverse()` — so the redirect was not implementable
   without first extending the mechanism.

`/projects/football/` and `/projects/tennis/` fix all three: real paths,
self-referencing canonical, and a merged multi-value filter
(`data_loaders._sport_filter_values`, DB *and* seed paths) that lists exactly
the five real projects per sport. Because they are real paths they also inherit
hreflang and sitemap coverage for free. Static routes are registered **before**
`projects/<slug:slug>/` — the slug converter matches `football` too, so the
wrong order would hand the URL to `project_detail()` and 404.

Removed with them: three templates, three views and the shared
`_sports_landing()` helper, their sitemap entries, `llm.txt` bullets, the
`visual_review.py` paths, `project_detail.html`'s related-solutions links
(now pointing at the collections), and two test modules (32 cases) that
asserted the retired pages. `docs/keyword-inventory.csv` retargets 7 keyword
rows.

Guarded by `pages/tests_project_collections.py` (12 cases). Three mutation
probes confirm the guards bite: narrowing either collection to a single enum
value turns 2 cases red, emptying the redirect table turns 2 red, and dropping
the sitemap entries turns 1 red. Restored byte-identical (md5 verified).

Titles/intros/descriptions for both collections go through `_t()`, so six new
`_SIDEBAR_I18N` entries cover fr/es/de/ru/ar — **these translations are new and
worth a native review**.

## 历史归档

v1.10.x 之前的条目原文按年份分卷存放（按版本号倒序）：

| 年份 | 归档文件 | 版本范围 | 条目数 |
|---|---|---|---|
| 2026 | [CHANGELOG-2026.md](docs/changelog/CHANGELOG-2026.md) | v1.2.1 – v1.9.10 | 31 |

### v1.10.x 之外的版本索引

- v1.9.10 — 2026-10-04
- v1.9.9 — 2026-10-03
- v1.9.8 — 2026-10-03
- v1.9.7 — 2026-10-03
- v1.9.6 — 2026-10-03
- v1.9.5 — 2026-10-02
- v1.9.4 — 2026-10-02
- v1.9.3 — 2026-10-02
- v1.9.2 — 2026-10-02
- v1.9.1 — 2026-10-02
- v1.9.0 — 2026-10-02
- v1.6.3 — 2026-09-24
- v1.6.2 — 2026-09-22
- v1.6.1 — 2026-09-14
- v1.6.0 — 2026-09-14
- v1.5.9 — 2026-09-14
- v1.5.7 — 2026-09-13
- v1.5.6 — 2026-09-12
- v1.5.5 — 2026-09-12
- v1.5.4 — 2026-09-12
- v1.5.3 — 2026-09-12
- v1.5.2 — 2026-09-12
- v1.5.1 — 2026-09-11
- v1.5.0 — 2026-09-10
- v1.4.6 — 2026-09-10
- v1.4.3 — 2026-09-10
- v1.4.2 — 2026-09-10
- v1.4.1 — 2026-09-10
- v1.4.0 — 2026-09-09
- v1.3.0 — 2026-08-21
- v1.2.1 — 2026-08-13
