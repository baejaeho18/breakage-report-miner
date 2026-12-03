# Breakage dataset report (53 records)

## broken_feature

| value | n |
|---|---|
| page_load | 14 |
| login_auth | 10 |
| layout_rendering | 9 |
| other | 4 |
| consent_cmp | 4 |
| video_audio | 4 |
| images_media | 3 |
| search_forms | 2 |
| account_settings | 1 |
| navigation_links | 1 |
| comments_social | 1 |

## culprit_list

| value | n |
|---|---|
| EasyPrivacy | 13 |
| AdGuard | 12 |
| EasyList | 11 |
| uBO_filters | 7 |
| other_list | 6 |
| unknown | 2 |
| regional_list | 2 |

## culprit_resource_kind

| value | n |
|---|---|
| cosmetic_element | 14 |
| third_party_functional_script | 8 |
| first_party_script | 6 |
| api_endpoint | 6 |
| third_party_tracker_script | 6 |
| other | 5 |
| third_party_ad_script | 3 |
| unknown | 3 |
| cdn_library | 2 |

## fix_type

| value | n |
|---|---|
| rule_removed_or_narrowed | 22 |
| exception_filter | 17 |
| cosmetic_exception | 8 |
| other | 4 |
| scriptlet | 2 |

## mixed_script

| value | n |
|---|---|
| no | 35 |
| unclear | 10 |
| yes | 8 |

## Mixed-script cases (mixed_script = yes)

- [#34539](https://github.com/uBlockOrigin/uAssets/issues/34539) **pussyspace.com** `www.pussyspace.com / st.pussyspace.com first-party image and frame paths (e.g. www.pussyspace.com/style/03/img/bg.png, [a-z].pussyspace.com/xv7/.../xv_NN_t.jpg)`: The lockdown exists because the same first-party pussyspace origin delivers both the content the user needs (thumbnails, logos, player button, poster images) and ad frames disguised as site resources (e.g. pussyspace.*/lazyload.io?ads=); maintainers note that when the lockdown was removed the site exploited it to serve unblocked ad frames, so blocking the origin kills images while allowing it lets ads through.
- [#31127](https://github.com/uBlockOrigin/uAssets/issues/31127) **nikkansports.com** `cdn.cxense.com/cx.js (also cdn.cxense.com/cx.cce.js, api.cxense.com/public/widget/data)`: Cxense/PIANO cx.js and the api.cxense.com widget endpoint render the site's own search results and homepage news lists (functional), while the same vendor is carried on tracking-oriented lists (Peter Lowe's Ad and tracking server list, EasyPrivacy) and the exceptions had to land in EasyPrivacy's and AdGuard Spyware's allowlists, showing a concurrent tracking/personalisation role.
- [#32857](https://github.com/uBlockOrigin/uAssets/issues/32857) **subito.it** `dd.subito.it.first-party-js.datadome.co`: The DataDome endpoint, served under a first-party-looking subdomain of subito.it, is required for the login flow to complete (login silently reloads without it), yet it was listed by anti-tracking lists (EasyPrivacy, AdGuard SpywareFilter) for its device-fingerprinting/data-collection role — so blocking breaks authentication while allowing it permits fingerprinting.
- [#30651](https://github.com/uBlockOrigin/uAssets/issues/30651) **porsche.com** `configurator.porsche.com/public/adobe-analytics-`: The blocked resource is a first-party Adobe Analytics bundle served from configurator.porsche.com (tracking role, which is why EasyPrivacy targeted it), but blocking it also disabled core configurator interactions (option changes, camera angle, closing the info modal), so the same script carried site functionality the user needed.
- [#28983](https://github.com/uBlockOrigin/uAssets/issues/28983) **ubisoft.com** `ubisoft.com.first-party-js.datadome.co`: The script is a CNAME-cloaked DataDome endpoint served under a Ubisoft-looking hostname: it was classified as tracking by EasyPrivacy (label 'fixable by EasyPrivacy', fix landed in easyprivacy_allowlist.txt, contributor noting 'cname / EP'), yet the login flow depends on it, since blocking it prevented the login page from loading at all. Both roles are therefore evidenced in the thread, though the thread does not detail the exact tracking/fingerprinting behaviour.
- [#25456](https://github.com/uBlockOrigin/uAssets/issues/25456) **startse.com** `google-analytics.com/mp/collect`: The blocked endpoint is Google Analytics' Measurement Protocol collect endpoint (pure analytics/tracking by nature), yet the site's post-login flow depended on that XHR completing: with it blocked the authStartseToken was removed after authentication. So the same request served both tracking and the functional auth/session path on startse.com.
- [#24782](https://github.com/uBlockOrigin/uAssets/issues/24782) **hotelfountaingate.com.au** `googletagmanager.com/gtm.js`: Google Tag Manager's gtm.js is a tag-management/analytics loader blocked by EasyPrivacy for tracking, but on this restaurant chain's sites it also injects the menu-link markup, which a maintainer confirms by noting the site's 'crucial codes' live inside googletagmanager; blocking it removes functionality, allowing it restores tracking.
- [#23830](https://github.com/uBlockOrigin/uAssets/issues/23830) **bristan.com** `sharethis.com/button/buttons.js`: The blocked resource is ShareThis' buttons.js, carried by both a privacy list (EasyPrivacy allowlist had to be amended) and social-widget lists (fanboy_social_allowlist, AdGuard SocialFilter), i.e. it is treated as tracking/social-widget code; at the same time the Bristan page's own JavaScript depends on the stLight API it defines, since blocking it stopped product listing and accordion functionality. uBO's resolution keeps the request blocked with $important while stubbing stLight, explicitly separating the needed API surface from the tracking endpoint.

## LLM synthesis (verify before use)

### Recurring patterns

- Consent/CMP infrastructure is load-bearing for page rendering: blocking or hiding the consent SDK (OneTrust/cookielaw, Cookiebot, Ketch, CookiePro, first-party cookie-banner bundles, cc-window) leaves the site stuck in its pre-consent blocked state (blank page, frozen scroll, dead overlay). Fix strategy is near-uniformly an allowlist of the consent endpoints, sometimes plus auto-consent scriptlets. (issues: #34578, #31613, #28961, #28044, #25877, #25450, #23221, #23207, #23228). *Implication:* CMP breakage is the single largest cluster and is highly template-able: a breakage dataset should carry a 'consent-gated rendering' label and record whether the repair was allowlist, auto-click/auto-cookie scriptlet (#28044, #25450), or blocking the consent script outright (#23207), since these have very different privacy costs.
- Generic cosmetic rules written for ad containers match first-party functional containers by class/attribute name (#adWrapper, [data-testid], :has([data-ad-feedback-label-id]), .category-advertorial, .book, div.gdpr, div[class*="banner"]); repair is either a `#@#` cosmetic exception or re-scoping/anchoring the selector. (issues: #34446, #33876, #31875, #24395, #24065, #25450, #28260). *Implication:* Pure-cosmetic, no-network breakage is a distinct class that needs DOM snapshots rather than request logs; it is also the cheapest class to detect automatically (selector matches an element containing form inputs, auth controls, or article text).
- Social-widget hide rules remove first-party controls that merely reuse share-button class names (.snsBox, .sns_list, .sharebar, .social_buttons, .bookmarks-container), killing social login and share/bookmark features. (issues: #33748, #25013, #24039, #30391). *Implication:* Class-name collision between 'social sharing' and 'social login/bookmarking' is a reproducible failure mode; a dataset field for 'selector collided with semantically different feature' would let a classifier be trained on the naming overlap.
- Blanket lockdown rules (`*$script,3p,domain=...`, `$frame,1p,domain=...`, `://ads.$~image`, `$xhr,method=post|patch`, AdGuard negated-regex 3p script rules) break sites when the site migrates hosts/paths or when a needed resource falls outside the hand-maintained allowlist; repair is `$badfilter`/exclusion-list growth or long tails of `@@` regexes. (issues: #34539, #27572, #26197, #25422, #23302, #33477). *Implication:* These are maintenance-debt failures, not vendor failures: the dataset should record asset-host/path migrations and allowlist staleness as a cause category, and note CNAME uncloaking as a confounder (#23302).
- Site-side anti-adblock detection, not the blocked resource itself, gates content: blocking an ad host or element triggers first-party code that replaces/destroys the page or gates downloads. (issues: #28050, #14480, #25696). *Implication:* For a breakage dataset the causal chain must be two-step (block -> detector -> gate); labelling the ad host as the 'functional dependency' would be wrong and would pollute mixed-script analysis.
- ClickFix `prevent-clipboard-write` scriptlet regexes false-positive on legitimate install-command copy buttons; repair is per-domain scriptlet exception or adding the domain to the scriptlet's excludeMatches list. (issues: #35455, #34022). *Implication:* Scriptlet-induced breakage from uBO's own lists has no network or DOM footprint, so detection requires instrumenting scriptlet side effects (clipboard, timers, prototypes) — a capability the dataset currently has no field for.
- Tag managers and analytics bundles carry site functionality: GTM removes a `loading` class or injects menu links, first-party Adobe Analytics bundles interaction handlers, GA `mp/collect` is in the post-auth token path. (issues: #23695, #24782, #30651, #25456, #23476). *Implication:* This is the core population for sub-function repair: the needed behaviour (one class removal, link injection, token continuation) is tiny relative to the tracking payload, so each case is a candidate for a surrogate rather than an allowlist.
- Piano/Cxense identity and content-delivery stack repeatedly straddles login, paywall prompts and content widgets (auth.piano.delfi.ee token verify, cdn.tinypass.com, cdn.cxense.com cx.js / widget data). (issues: #34237, #24384, #31127). *Implication:* Vendor-level recurrence justifies a vendor/endpoint taxonomy column; one well-studied Piano surrogate would repair several sites at once.
- DataDome first-party-js bot protection is required for login submission to validate; repair is a `$script`(+`$xmlhttprequest`) exception scoped to the auth subdomain. (issues: #32857, #28983). *Implication:* Anti-fraud/bot-protection scripts are structurally mixed (fingerprinting + token issuance) and are the clearest repair target where a stub cannot work — the token must come from the vendor, so research should focus on payload minimisation rather than neutering.
- Repair by functional stub/surrogate instead of allowlisting already appears in the corpus: defining `stLight`/`stLight.options` as no-ops, redirecting the Ad-Shield loader to a neutered surrogate, forcing `visibility: visible` to replace GTM's class removal, auto-clicking/auto-cookie-setting to replace the CMP, and CSS repositioning to replace an ad element's layout contribution. (issues: #23830, #25696, #23695, #28044, #25450, #33466). *Implication:* These are ground-truth examples of sub-function repair and should be the labelled positives for that half of the research; the dataset should record the stub's API surface (which globals/properties/side effects had to be faked).
- First-party endpoints that look like tracking are required by site features: /cdn-cgi/trace for status charts, counter.wikiwiki.jp for the dynamic content loader, obfuscated kick.com paths for login, first-party POST/PATCH XHR for favouriting. (issues: #25966, #23969, #33477, #26197). *Implication:* First-party-ness is a weak privacy signal and a strong functionality signal; dataset should flag 1p-vs-3p plus whether the blocking list was later corrected upstream (EasyPrivacy deleted the rule in #25966).
- Engine-side (uBO Lite / DNR conversion) bugs, not list rules, produced breakage: dropped domain scoping made a regional rule generic, and a skipped regex-hostname redirect/scriptlet left an anti-adblock gate intact. (issues: #28260, #25696). *Implication:* A breakage dataset keyed only on filter rules will mislabel these; records need an 'engine/build' cause category and a blocker-variant field (uBO vs uBOL).
- Ad-script and ad-element presence is a rendering precondition: lazily injected page content only appears when adsbygoogle.js loads, and a hidden ad element's removal displaces adjacent icons. (issues: #25281, #33466). *Implication:* Layout/flow coupling to ad slots is a repair class solvable with CSS or stubbed ad APIs; separating 'needs the ad script's API' from 'needs the ad element's box' would make these tractable.

### Mixed-script candidates for repair research

- Cxense/PIANO `cx.js` + `cx.cce.js` + `api.cxense.com/public/widget/data`: the same vendor stack performs behavioural profiling and renders the search-results list and homepage top-news beyond item four into dynamically generated `div[id^="cx_"]` containers. Repaired by broad per-domain allowlists across dozens of publishers. (issues: #31127). *Implication:* Prime sub-function repair target: the widget-data endpoint is separable from the profiling beacons, and a surrogate that renders widget content without identity sync would fix a large multi-publisher allowlist at once.
- DataDome `*.first-party-js.datadome.co`: fingerprinting/bot-detection signals plus the validation token the login POST requires. Fix had to allowlist script (and XHR) on the auth host. (issues: #32857, #28983). *Implication:* Study for payload-minimising proxying rather than stubbing: the functional output is a single server-issued token, so the research question is how much of the collected signal set can be withheld before validation fails.
- Analytics scripts/endpoints inside the authentication and interaction path: GA `mp/collect` whose cancellation dropped `authStartseToken`, and a first-party `adobe-analytics-` bundle whose blocking killed configurator option clicks, viewing-angle controls and the popup close button. (issues: #25456, #30651). *Implication:* Clearest 'functionality accidentally bundled into analytics' cases; both are candidates for a stub that satisfies the site's callback/sequencing expectations while dropping the beacon (bundle-level for Porsche, request-level for the GA collect call).
- Google Tag Manager as a functional code host: injecting the PDF menu links, and (per the reporter's analysis) removing the `loading` class that keeps `<html>` hidden. (issues: #24782, #23695). *Implication:* GTM containers mix site-authored DOM code with tag firing; #23695 shows the cheap CSS-only repair and #24782 shows the case where allowlisting was the only option — contrasting them measures how far CSS/scriptlet repair can substitute for allowlisting GTM.
- ShareThis `buttons.js`: a tracking/sharing SDK whose `stLight` global was referenced by the page's own product-list, 'Load more' and spec-expander code; fixed by stubbing `stLight` and `stLight.options` as no-ops while keeping the script blocked. (issues: #23830). *Implication:* Already-solved exemplar of successful sub-function repair with zero data leak — use as the reference pattern and as a positive label for 'stub suffices'.
- Piano identity endpoints gating auth/paywall UI: `auth.piano.delfi.ee/id/api/v1/identity/token/verify?browser_id=` (login form never rendered) and `cdn.tinypass.com/api/tinypass.min.js` (video login prompt never shown). Both labelled unclear in the records. (issues: #34237, #24384). *Implication:* Needs payload inspection to resolve: the `browser_id` parameter suggests identity/tracking reuse alongside session verification, exactly the ambiguity a mixed-script dataset must adjudicate with request-body evidence.
- Experimentation and ad-delivery scripts as rendering dependencies: Optimizely datafile JSON gating everything below the top bar, and `adsbygoogle.js` gating lazily injected bottom-of-page content. Both unclear in the records. (issues: #28164, #25281). *Implication:* Worth studying because feature-flag/ad SDKs expose small, well-documented APIs; a local stub serving a default datafile or a no-op adsbygoogle queue is plausible and testable.
- First-party endpoints combining telemetry-like shape with feature data: `downdetector.com/cdn-cgi/trace` feeding the status charts, and `counter.wikiwiki.jp` both rendering a hit counter and unblocking the dynamic content loader. (issues: #25966, #23969). *Implication:* Both are candidates for a redirect-rule surrogate returning minimal synthetic data (geo/IP fields, a counter value) so the chart/loader proceeds without a real beacon.
- Obfuscated first-party paths serving both anti-bot/telemetry and the login flow on kick.com, and first-party POST/PATCH XHR on kemono.su carrying the favourite action. (issues: #33477, #26197). *Implication:* Shows method/path-level blanket rules need per-action granularity; a dataset of (endpoint, HTTP method, user action) triples would let repair work at the request level instead of host level.

### Dataset gaps

- No request-level artefacts: records describe symptoms and fixes in prose but carry no HAR/request logs, response bodies, or request payloads, so claims like 'this endpoint does both tracking and auth' cannot be verified — which is why so many records are mixed_script="unclear" (#34237, #33477, #28164, #25281, #25966, #23969, #24384, #28394, #27572, #14480).
- No vendor/product taxonomy field. OneTrust/cookielaw, Cookiebot, Ketch, CookiePro, DataDome, Piano/Cxense/tinypass, GTM, Adobe Analytics, Optimizely, ShareThis all recur but must be recovered by string-matching free-text `culprit_resource` and `functional_dependency`.
- No code-level localisation of the needed sub-function. Only #23830 names the exact API (`stLight`, `stLight.options`); elsewhere the dependency is inferential ('appears to be gated on', 'apparently relies on'), which is insufficient ground truth for training or evaluating a repair tool.
- No privacy-cost measurement of the accepted fix. Many repairs are broad allowlists (#31127, #25500, #25281, #28983, #32857, #30651, #25456, #24782) but nothing records what data began flowing again, so the dataset cannot score repair strategies on the functionality/leak trade-off.
- Missing or unknown provenance in a large share of records: `culprit_filter` is null in roughly a third of cases (#34022, #33748, #30391, #25877, #25696, #25456, #24782, #25013, #23830, #23221, #23207, #28561, #23228 partially) and `culprit_list` is "unknown" (#14480, #28044) or coarse "other_list"; attribution to a specific list/rule is the dataset's primary key and is often absent.
- No versioning or timeline: no list-version/commit, no issue date, no uBO/uBOL version, and no record of whether the upstream list later corrected itself (noted only in prose for #25966 and #27572). Reproducibility and regression tracking are impossible.
- No reproduction harness: no exact URLs for the broken view (several records only reference paths in prose, e.g. /klient/konto, /privacy-request, /menus), no required account/geo/locale state, and no automated success criterion for 'feature works again'.
- No negative controls or non-breakage baseline. Every record is a confirmed breakage, so nothing supports precision estimates for a breakage detector or for 'blocked but harmless' cases.
- Blocker-variant and engine-cause dimension is missing: #28260 and #25696 were uBO Lite DNR/scriptlet conversion bugs rather than bad rules, yet the schema still forces a culprit list/filter, mislabelling the cause.
- Scriptlet-induced breakage lacks any representation of the scriptlet's observable side effect. #35455 and #34022 have no network or DOM footprint at all, so nothing in the record would let an automated crawler detect that class.
- No severity/scope field (total page failure vs one hidden control) and no indication of how many domains the culprit rule affected beyond those listed, so breakage cannot be weighted by user impact.
- No distinction in the schema between network-layer, cosmetic-layer, scriptlet-layer and layout-coupling breakage, although the corpus clearly contains all four (e.g. #33876 cosmetic-only, #33466 layout coupling, #35455 scriptlet, #28394 network).
- Sampling bias: the corpus is drawn from one blocker's issue tracker and skews to NSFW, Japanese and niche sites; mainstream checkout/paywall flows are thinly covered (no e-commerce checkout failure at all, and the one payment-adjacent case #28164 is unresolved as to cause).
- No record of repair attempts that failed. Only final accepted fixes are stored, so there is no evidence about when a stub or `$redirect` surrogate was tried and proved insufficient — exactly the negative signal sub-function repair research needs.
- Asset-host/path migration, the root cause in #34539, is not a first-class field, so the dataset cannot measure how often breakage comes from site-side change rather than new rules.

_Citation check: 0 cited issue numbers not in the dataset []_
