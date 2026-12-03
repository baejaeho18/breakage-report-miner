# Spot-check of `mixed_script = yes` records (final run; AI-assisted first pass, author must confirm)

Each record was compared with its full thread (report, comments, fix commit).

| Issue | Site | Blocked resource | Verdict | Note |
|---|---|---|---|---|
| #31127 | nikkansports.com | Cxense/Piano `cx.js`, `cx.cce.js`, widget API | justified | on 3 tracker lists, but renders search results / top news |
| #32857 | subito.it | DataDome first-party CNAME script | justified | bot-detection fingerprinting + token the login POST needs |
| #28983 | ubisoft.com | DataDome first-party CNAME script | justified | same vendor pattern as #32857 |
| #30651 | configurator.porsche.com | first-party `adobe-analytics-` bundle | justified | analytics bundle also drives configurator UI |
| #25456 | startse.com | Google Analytics `mp/collect` XHR | justified | login token flow waits on the analytics XHR |
| #24782 | hotelfountaingate.com.au | Google Tag Manager `gtm.js` | justified | GTM injects the menu links |
| #23830 | bristan.com | ShareThis `buttons.js` | justified | page code calls the `stLight` global; fixed by a no-op stub |
| #34539 | pussyspace.com | first-party image/ad paths | over-call | anti-adblock lockdown on one origin, not a mixed script |

Result: 7/8 justified, 1/8 over-call.

Run-to-run variance: in the first run #34237 (delfi.ee, Piano) and #25966 (downdetector) were `yes`;
in the final run #34237 became `unclear` (the reporter only says the URL "might" contain tracking) and
#25966 became non-mixed. The first-run #25966 call was an over-call.
