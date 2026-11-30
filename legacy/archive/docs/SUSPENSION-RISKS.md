# Why the blog was likely suspended, and how to avoid it happening again

Blogger did not give a reason that is recorded in the Takeout, so this is an assessment
based on what the export contains.

## What the archive contains

| Period | Live posts | What the content looks like |
|---|---|---|
| 2020–2021 | 12 | Own posts (tools, scripts) |
| 2022–2024 | 4,028 | Mostly the source article's full RSS text, often unedited (publisher footers such as "The post … appeared first on …", WordPress markup, newsletter boxes) |
| 2025–2026 | 5,126 | AI-rewritten versions of source articles, with a "from Source / -via DynaSage" credit |

Images in posts are hotlinked from the publishers (androidheadlines.com, macrumors.com,
mashable.com, hackaday.com, kotaku.com, …). About 3,100 posts contain clear signs of
verbatim copying.

## The likely causes

1. **Scraped / auto-generated content.** Google's spam policies (Blogger and Search) treat
   "scraped content" and "automatically generated content intended to manipulate rankings"
   as violations. Thousands of near-copies of other sites' articles, published automatically,
   is the textbook case. A credit link does not change this.
2. **Copyright.** Full-text republishing of news articles and their images without a licence
   is copyright infringement in most countries, even with attribution. Publishers file DMCA
   notices; enough of them gets an account suspended.
3. **SMS/call "bomber" posts.** A few early posts (and `/p/bomb.html`) distribute SMS/call
   flooding scripts and apps. They are restored on the owner's instruction. Platforms
   (GitHub, Google, AdSense) treat such content as abusive and are a likely trigger for a
   takedown; if you want to reduce the risk to the rest of the blog, `hidden` or `noindex`
   them with the staged release tool (README section 5).

## What the same content risks on the new host

- **GitHub** processes DMCA notices against repositories and GitHub Pages sites and has a
  repeat-infringer policy. Repeated valid notices can disable the repository *and* the site.
  Because the repository must be public for free GitHub Pages, every post (including drafts and
  hidden posts) is publicly readable on GitHub.
- **Google Search** can demote or deindex a site with large amounts of scraped content
  ("site reputation" and "scaled content abuse" policies), even if it is not suspended anywhere.
- **AdSense** can reject or disable the account for "low value / replicated content".

You chose to restore everything as it was. The staged-release controls exist so you can
reduce the risk at any time without losing anything:

- `noindex` keeps a post online but asks search engines not to index it.
- `hidden` removes the page from the site; the file stays in the repo and the URL can be
  restored with one click.
- Admin → Staged release can apply either to a date range (for example the 2022–2024
  verbatim era), a label, or a list of URLs.

## Safeguards built into the new automation

| Safeguard | Where |
|---|---|
| Review queue by default (automated posts are drafts until you approve them) | `automation/config.json` → `"mode": "review"` |
| Automation off until you switch it on | `"enabled": false` |
| Low daily cap (default 5) and max 2 per run | `daily_cap`, `max_per_run` |
| Prompt requires an original summary **plus commentary**, no copied sentences | `prompt` |
| Feeds marked "reuse not allowed" get a short summary; commentary is the main part | `reuse_allowed` per feed |
| No source images are copied or hotlinked by automation | `automation/run.py` strips `<img>` |
| Visible source credit with `rel="nofollow"` on every automated post | `automation/run.py` |
| Contact page and DMCA/disclaimer page stay linked in the menu | `/p/contacts.html`, `/p/disclaimer.html` |

## Best practices

- Keep the review queue on. Read each automated draft and add something of your own before
  approving it.
- Prefer sources that explicitly allow reuse (Creative Commons, press releases, official blogs
  with syndication terms). Mark the others `reuse_allowed: false`.
- Respond to takedown requests quickly: Admin → Posts → select → Hide (or Delete).
- Keep ads off posts you did not substantially write yourself; ad networks review content.
- Consider releasing the 2022–2024 archive as `noindex` or `hidden` and publishing only
  original or substantially rewritten posts.
