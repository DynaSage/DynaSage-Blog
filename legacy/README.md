<div align="center">

# DynaSage Tech Blog
[![Buy Me A Coffee](https://img.shields.io/badge/Buy_Me_A_Coffee-FFDD00?style=flat&logo=buy-me-a-coffee&logoColor=black)](https://www.buymeacoffee.com/utsanjan)
[![Hugo](https://img.shields.io/badge/Hugo-0.170.1-FF4088?logo=hugo&logoColor=white)](https://gohugo.io/)
[![GitHub Pages](https://img.shields.io/badge/Hosted%20on-GitHub%20Pages-222222?logo=githubpages&logoColor=white)](https://pages.github.com/)
[![GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](https://github.com/features/actions)
[![Pagefind](https://img.shields.io/badge/Search-Pagefind%201.3.0-4B5563)](https://pagefind.app/)
[![Disqus](https://img.shields.io/badge/Comments-Disqus-2E9FFF?logo=disqus&logoColor=white)](https://disqus.com/)
[![Languages](https://img.shields.io/github/languages/top/DynaSage/DynaSage-Blog?color=light%20green&style=flat)](https://github.com/DynaSage/DynaSage-Blog)

The [**DynaSage blog**](https://blog.dynasage.com), restored from the Google Takeout export of the suspended Blogger blog and rebuilt as a static Hugo site, is hosted free on GitHub Pages. Every live post, page, label, and archive from the Takeout is back at its original URL, and the blog's own customized Median UI theme has been ported 1:1, with the same HTML, CSS, scripts, widgets, and Disqus comments.

A Blogger-style admin dashboard handles writing, scheduling, and layout, and client-side Pagefind search replaces Blogger's search. Everything runs on the GitHub Pages and GitHub Actions free tiers, so the only cost is the domain.
</div>

---

## Overview

The theme is the blog's own Blogger theme (the customized **Median UI** template from `theme-layouts.xml`), ported 1:1: same HTML, CSS, scripts, widgets, URLs, and Disqus comments.

| Feature | Details |
|---|---|
| **Posts** | 9,166 live (+351 drafts) at their original `/YYYY/MM/slug.html` URLs |
| **Pages** | 6 at `/p/…html` |
| **Labels** | 3,266 label pages at `/search/label/<Name>` |
| **Archive** | `/YYYY/` and `/YYYY/MM/` |
| **Comments** | Disqus (`dopesatan`, as before) + 2 imported Blogger comments |
| **Search** | `/search?q=` (Pagefind, client-side) |
| **Feeds** | `/feeds/posts/default`, `/atom.xml`, `/rss.xml`, `/sitemap.xml` |
| **Admin** | `/admin/` (Blogger-style dashboard) |
| **Cost** | GitHub Pages + GitHub Actions free tier. You pay only for the domain. |

> [!NOTE]
> Everything live in the Takeout has been restored. The only exception is one post that was already in Blogger's trash.

**Related project:** [PD-Runner-Revive](https://github.com/BH1SCW/PD-Runner-Revive)

---

## Table of Contents

**Getting started**
- [1. Setup](#1-setup)
- [1a. Media site (search index + uploaded images)](#1a-media-site-search-index--uploaded-images)
- [2. DNS record for blog.dynasage.com](#2-dns-record-for-blogdynasagecom)
- [3. Logging into the admin](#3-logging-into-the-admin)

**Day-to-day use**
- [4. Writing and publishing a post](#4-writing-and-publishing-a-post)
- [5. Staged release of the archive](#5-staged-release-of-the-archive)
- [6. Managing the automation (replaces Make.com)](#6-managing-the-automation-replaces-makecom)

**Operations**
- [Room to grow (the 1 GB limit)](#room-to-grow-the-1-gb-limit)
- [7. Backup](#7-backup)
- [8. Moving to another host](#8-moving-to-another-host)

**Reference**
- [How it works](#how-it-works)
- [Free-tier limits this relies on](#free-tier-limits-this-relies-on)
- [Blogger features that could not be reproduced exactly](#blogger-features-that-could-not-be-reproduced-exactly)

---

## 1. Setup

1. **Push this repository** to `github.com/DynaSage/DynaSage-Blog` (public).

   > [!IMPORTANT]
   > This repository was created as a *fork* of `microsoft/windows-rs`. GitHub does not run workflows in a fork until you open the **Actions** tab and click **"I understand my workflows, go ahead and enable them"**. You only need to do this once.

   - **Recommended:** detach the repository from the fork network. Go to *Settings → Danger Zone → Leave fork network* if your account shows that option; otherwise, ask GitHub Support to "detach this fork". The blog shares nothing with that project, and its history has been replaced with a fresh one.

2. **Turn on GitHub Pages:** repository → *Settings → Pages → Build and deployment → Source: **GitHub Actions***.

3. **Run the first build:** *Actions → Build and deploy → Run workflow*. It takes a few minutes. The run summary shows the build time, file count and size.

4. **Secure your account:** enable two-factor authentication on GitHub (*Settings → Password and authentication*). Anyone with write access to this repository can change the blog.

5. **(Recommended) Verify the domain** so that nobody else can claim `blog.dynasage.com` on GitHub: *Organization settings → Pages → Add a domain → `dynasage.com`*, then add the TXT record it shows.

6. **Set up the media site** ([section 1a](#1a-media-site-search-index--uploaded-images)). The blog works without it, but the media site is what keeps the blog under GitHub Pages' 1 GB limit as you add posts.

---

## 1a. Media site (search index + uploaded images)

A second free GitHub Pages site, `https://dynasage.github.io/media/`, holds the search index (~70 MB, growing with every post) and the images uploaded in the admin, so neither counts against the blog's 1 GB. No DNS change is needed.

1. Create a **public** repository `DynaSage/media` (empty, no README).

2. Push the starter files from this repository:

   ```bash
   cd tools/media-repo
   git init -b main && git add -A && git commit -m "Media site"
   git remote add origin https://github.com/DynaSage/media.git && git push -u origin main
   rm -rf .git
   ```

3. In `DynaSage/media`: *Settings → Pages → Source: **GitHub Actions***.

4. Allow the blog's build to push the search index there with a deploy key:

   ```bash
   ssh-keygen -t ed25519 -N "" -C "blog search index" -f media_key
   ```

   - In `DynaSage/media` → *Settings → Deploy keys → Add deploy key*: paste `media_key.pub` and tick **Allow write access**.
   - In `DynaSage/DynaSage-Blog` → *Settings → Secrets and variables → Actions → New repository secret*: create `MEDIA_DEPLOY_KEY` and paste the whole of `media_key`.
   - Delete both key files from your computer.

5. Include `DynaSage/media` in your admin token ([section 3](#3-logging-into-the-admin)).

> [!NOTE]
> Until this is done, the search index stays on the blog site, and images are stored in the blog repository, exactly as before. Nothing breaks.
>
> If the organization's site `dynasage.github.io` has a custom domain, set `mediaBase` in `hugo.toml` to that address + `/media/`.

---

## 2. DNS record for blog.dynasage.com

> [!WARNING]
> Change **only** the `blog` record at your DNS provider. Leave every other record (MX/email, `www`, other subdomains) untouched.

| Type | Name | Value | TTL |
|---|---|---|---|
| `CNAME` | `blog` | `dynasage.github.io` | Auto / 3600 |

If a record named `blog` already exists (it pointed to Blogger: `ghs.google.com`), **edit** it. Don't add a second one. Then:

1. *Settings → Pages → Custom domain*: enter `blog.dynasage.com` → **Save** (the `CNAME` file is already in `static/`).
2. Wait for the DNS check to pass and the certificate to be issued (minutes to a few hours), then tick **Enforce HTTPS**.
3. Verify:

   ```bash
   python tools/verify_urls.py https://blog.dynasage.com --variants
   ```

### Testing before the switch

A GitHub *project* site is served under a sub-folder (`dynasage.github.io/DynaSage-Blog/`). The original theme uses root paths (`/css/…`, `/js/…`), so it cannot render correctly there. Test locally instead, with a server that follows GitHub Pages' rules:

```bash
hugo                                   # builds into public/
python tools/build_index.py public
npx -y pagefind@1.3.0 --site public --force-language en   # search index
python tools/serve.py public 8080      # GitHub-Pages-like server
python tools/verify_urls.py http://localhost:8080 --variants
```

---

## 3. Logging into the admin

Open **`https://blog.dynasage.com/admin/`**.

1. **Create a token:** GitHub → *Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.

   | Setting | Value |
   |---|---|
   | Resource owner | **DynaSage** |
   | Repository access | **Only select repositories → `DynaSage-Blog`** and **`media`** |
   | Permissions | **Contents: Read and write**, **Actions: Read and write** (Metadata: read is automatic) |
   | Expiration | Your choice (90 days is a good balance; you'll be asked for a new token when it expires) |

2. **Paste the token** on the admin login page. It is stored only in your browser (session-only unless you tick **"Keep me signed in"**) and is sent only to `api.github.com`. The admin page loads no third-party scripts and is `noindex`.

3. **Optional:** *Settings → Only allow this GitHub username*.

4. **Email & password login (recommended):** in *Settings → Email & password login*, enter your email and a long password (12+ characters, not used anywhere else) and click **Save login**. After the next rebuild, the login page asks only for email and password. A link to the token form stays on that page as a fallback.

   - **How it works:** your token and repository settings are encrypted (AES-256-GCM, with the key derived by PBKDF2-SHA256 using 600,000 rounds over email + password) and committed as `static/admin/login.json`. Only the right email + password combination decrypts it, and the email itself is not stored.
   - **When the token expires, or you replace it:** sign in with the new token and save the login again. **Remove** deletes the file, and the page goes back to asking for a token.

   > [!CAUTION]
   > `static/admin/login.json` is public, so the password is what protects the token. A weak password could be guessed offline.

### Why a token instead of OAuth through a Cloudflare Worker?

Both are free, but a fine-grained token limited to this one repository needs no server, no OAuth app and no client secret. That means fewer moving parts and nothing that can leak from the public repository. The admin can do nothing that the token cannot.

### How the admin is organised

The admin copies Blogger's dashboard (same menu, pages, dialogs and wording) in the blog's own dark colors; **Automation** is the one addition.

**Code:** `static/admin/`

| File | Responsibility |
|---|---|
| `admin.js` | Core |
| `posts.js` | Post list and editor |
| `layout.js` | Layout |
| `settings.js` | Settings |
| `pages.js` | Stats / Comments / Earnings / Theme / Reading List / Automation |

Every save is one Git commit with the summary `"initial commit"`.

- **Layout** edits `data/layout.json`: the theme's sections and gadgets with their visibility, titles, order and settings (generated from the original theme by `tools/build_layout_data.py`). HTML/JavaScript and Text gadget content is stored in `snippets/widget-<ID>.html`. The templates (`layouts/_partials/layout-section.html`, `layout-widget.html`) render the visible gadgets in order; the original theme's gadgets keep their exact theme markup.
- **Settings** are kept in `data/settings.json` (seeded from the Blogger Takeout). Settings that change the site are also written where the site reads them:
  - title, language, time zone, posts per page and search description → `hugo.toml`
  - `robots.txt`, `ads.txt`, `CNAME`, redirects and the favicon → `static/`
  - HTTPS and author invitations → through the GitHub API
  - Google Analytics ID, "Visible to search engines" and Custom 404 → read by the templates
- **Trash:** deleting a post moves it to Trash (`trashed: true`, not built). **Delete forever** removes the file.

---

## 4. Writing and publishing a post

Go to **Admin → New Post**.

**Editor**
- **Compose view** (WYSIWYG) or **HTML view**.
- Toolbar for headings, bold/italic, links, lists, quotes, alignment, YouTube embed, **Jump break** and **image upload**.
  - Uploaded images are resized to 1200 px WebP in your browser and stored in the media site under `uploads/YYYY/MM/`. Without the media site, they are stored in `static/images/uploads/` of this repository.

**Right panel**
- **Publish / Update**, **Save as draft**, **Preview**
- Status (published / no-index / hidden)
- **Labels**
- **Published on**: a future date **schedules** the post; the hourly build publishes it
- **Permalink** (automatic or custom)
- **Search description**
- **Allow comments**

**Publishing**
- Every save is one Git commit. The build status chip (top bar) shows when the site is live again (usually 3–6 minutes).
- Pages: **Admin → Pages → New page**.

**Without the admin:** add a file `content/posts/YYYY/MM/my-post.html` with the same front matter as any existing post, and push.

---

## 5. Staged release of the archive

Every post has a `release:` field in its front matter:

| Value | Effect |
|---|---|
| `published` | Built and indexed (all 9,166 restored posts start here, as you asked) |
| `noindex` | Built, but with `<meta name="robots" content="noindex">` and left out of `sitemap.xml` |
| `hidden` | Not built (the URL returns 404). The file and its `url-map.csv` entry stay, so it can be restored at any time |

**Change many posts at once** using any of the following:

- **Admin → Staged release**: by date range, label, a list of URLs from analytics, and/or a count; a dry run comes first.
- *Actions → Staged release*.
- Locally:

  ```bash
  python tools/release.py --action noindex --from 2022-01-01T00:00:00+05:30 --to 2024-12-31T23:59:59+05:30 --dry-run
  ```

**Single posts:** Admin → Posts → select → **Publish / Hide / No-index**.

---

## 6. Managing the automation (replaces Make.com)

`.github/workflows/automation.yml` runs **every 3 hours**:

1. **Reads feeds** from `automation/config.json` (Admin → Automation: add/remove feeds, switch them on or off, and mark whether each source allows reuse).
2. **Skips items** that have already been processed (`automation/state.json`).
3. **Rewrites with Gemini** (summary + commentary + credit). The provider is swappable: set `"provider": "openai"` and `openai_compatible_base_url` to use any OpenAI-compatible free API (OpenRouter free models, Groq, a self-hosted model).
4. **Writes posts** with a title, slug, labels, meta description, and a `rel="nofollow"` source credit. Source images are not copied.
   - **Labels come from a fixed list**, so automation never creates new labels (each new label adds pages to the site):
     - `labels_allowed`: the AI may pick from these
     - each feed's own `labels`: always added
     - `labels_default`
     - at most `max_labels` (3)
   - Edit them in **Admin → Automation**.
5. **Review mode (default):** posts arrive as drafts in **Admin → Automation → Review queue** (**Approve / Reject**). Setting `"mode": "publish"` publishes directly.
6. **Rate limits:** retries with exponential backoff on rate limits; limited by `daily_cap` (default 5) and `max_per_run`. Every run is logged to `automation/runs.json` and shown in the admin.
7. **Keep-alive:** makes an empty commit if the repository has had no commits for 45 days (GitHub disables scheduled workflows after 60 days of inactivity).
8. **Failure alerts:** on failure, it opens a GitHub issue (GitHub emails you) and the run is marked red.

### Switching it on

1. Add the secret `GEMINI_API_KEY` under *Settings → Secrets and variables → Actions → New repository secret* (free key from <https://aistudio.google.com/apikey>, no card required).
2. Set `"enabled": true` in **Admin → Automation**.

> [!WARNING]
> Read [`docs/SUSPENSION-RISKS.md`](docs/SUSPENSION-RISKS.md) before enabling the automation.

---

## Room to grow (the 1 GB limit)

GitHub Pages allows a published site of up to **1 GB**. With 9,166 posts, the blog is about **500 MB**, so it can take roughly another **5,000–8,000 posts** at the current size per post (~55 KB page + its share of label, archive and page-list pages).

**How it stays small:**

- **Shared theme blocks.** The header, menu, sidebar and post widgets are identical on thousands of pages. Each is served once as a small cached file (`/shared/*.js`) that writes the same HTML at the same spot while the page loads (`layouts/_partials/shared.html`). The page looks and works the same; it needs JavaScript, as the theme already did.
- **Media site** for the search index and uploads ([section 1a](#1a-media-site-search-index--uploaded-images)).
- **Theme CSS/JS and icons** served as cached files; markup minified.
- **Images** stay hotlinked, as on Blogger (0 bytes here).
- **Automation labels** from a fixed list.

Each build's summary shows the size and **warns above 950 MB**. If you ever get close, either hide or `noindex` old posts you no longer need ([section 5](#5-staged-release-of-the-archive); hidden posts are not built), or move to a host without a size limit ([section 8](#8-moving-to-another-host)).

---

## 7. Backup

Everything (posts, pages, images, theme, settings) is stored as plain files in this repository.

```bash
git clone https://github.com/DynaSage/DynaSage-Blog.git          # full backup with history
git -C DynaSage-Blog pull                                         # update it later
```

- **Export as a single file:** GitHub → *Code → Download ZIP*, or:

  ```bash
  git bundle create blog.bundle --all
  ```

- **Restore:** push the clone/bundle to any new repository and repeat [Setup](#1-setup).
- **Original Google Takeout:** kept in `legacy/blogger/` and can be re-imported with `python tools/migrate.py`. It is not in this repository (see `.gitignore`). To get it back, download the Takeout zip from [here](https://mega.nz/file/g7ABVaRI#n-OQJ1KKXg-7sMG98FfkF1_J4Xc7-qgoihpBKufifUM) and extract it into `legacy/blogger/`.

  > [!WARNING]
  > `tools/migrate.py` rewrites `content/posts`, so commit or back up your edits first.

- **Uptime monitoring:** a free UptimeRobot account (50 monitors, 5-minute checks, email alerts) → HTTP monitor for `https://blog.dynasage.com/`.

---

## 8. Moving to another host

The repository builds anywhere Hugo runs: run `hugo`, then `cp public/atom.xml public/feeds/posts/default`, `python tools/build_index.py public`, and `npx pagefind --site public --force-language en`.

**Build settings for any host:**

| Setting | Value |
|---|---|
| Build command | see below |
| Output directory | `public` |
| Environment variable | `HUGO_VERSION=0.170.1` |

```bash
hugo && mkdir -p public/feeds/posts && cp public/atom.xml public/feeds/posts/default && python3 tools/build_index.py public && npx -y pagefind@1.3.0 --site public --force-language en
```

### Netlify

Free plan; supports private repositories, so drafts and settings can stay private. Use the same build command, with publish directory `public`.

> [!NOTE]
> Netlify's free plan has monthly limits on bandwidth and build minutes that change over time. Check the current plan before relying on it.

### Cloudflare Pages

**Cloudflare Pages does not fit as is.** Its free plan allows 20,000 files per deployment, and this site has about 24,800 (15,000 pages + 9,800 search-index files). It would only work without the Pagefind index or after removing pages.

---

## How it works

| Path | What it is |
|---|---|
| `content/posts/YYYY/MM/*.html` | Posts: front matter + the original Blogger HTML body |
| `content/p/*.html` | Static pages |
| `content/search/label/*/_index.md` | One list page per label, with its exact Blogger URL |
| `content/archive/` | `/YYYY/` and `/YYYY/MM/` archive pages |
| `layouts/` | The Blogger theme as Hugo templates (`_partials/blogger/*` are generated from the theme by `tools/build_layouts.py`; `_partials/shared.html` serves repeated blocks once) |
| `tools/refresh_content.py` | Run by the deploy workflow before Hugo: label pages and counts, plus year and month archive pages for the current posts |
| `snippets/` | Theme `<script>`/`<style>` blocks and HTML-widget contents, inserted byte-for-byte |
| `static/css/skin.css` | The theme's `b:skin` CSS with Blogger variables resolved |
| `static/js/theme/` | Theme scripts (dark mode, lazy loading, translate, cookies, infinite scroll, …) |
| `static/admin/` | The admin panel |
| `data/` | Labels, comments, popular posts |
| `automation/` | Feed automation (config, state, run log, script) |
| `tools/` | Migration, theme port, staged release, admin index, URL verification, local server |
| `tools/media-repo/` | Starter files for the `DynaSage/media` repository ([section 1a](#1a-media-site-search-index--uploaded-images)) |
| `url-map.csv` | Every old Blogger URL → new path and expected result |
| `legacy/` | Original Takeout and old repository files (not deployed) |

### Re-generating from the Takeout

```bash
python tools/migrate.py                                   # posts, labels, archive, url-map
python tools/theme_extract.py && python tools/build_layouts.py   # theme
```

---

## Free-tier limits this relies on

| Service | Free limit | How the site stays inside it |
|---|---|---|
| **GitHub Pages** | Public repository; published site ≤ 1 GB; ~100 GB/month soft bandwidth; deploy ≤ 10 min | See [Room to grow](#room-to-grow-the-1-gb-limit): ~500 MB now; shared theme blocks, media site for search and uploads, hotlinked images; the build summary warns above 950 MB |
| **GitHub Pages (media site)** | A second site with its own 1 GB | Search index (replaced each build) + uploaded images |
| **GitHub Actions** | Unlimited minutes for public repositories | Hourly build + 3-hourly automation |
| **Gemini API** | Free tier with per-minute and per-day request limits that Google changes over time; free-tier prompts may be used by Google to improve its products | Low daily cap, backoff on HTTP 429, swappable provider |
| **Disqus** | Free plan shows Disqus ads in the comment box | Same as on Blogger |
| **Pagefind** | Runs in the build; no service | — |

---

## Blogger features that could not be reproduced exactly

| Blogger | Here |
|---|---|
| Blogger comment form (iframe) | Disqus (already on the blog) for new comments; the 2 Blogger comments are shown statically |
| Popular Posts computed from view counts | List in `data/popular.json` (Admin → Layout); pre-filled with the blog's last popular posts |
| Built-in Stats | GoatCounter (`goatcounter = "dynasage"` in `hugo.toml`) counts visitors. Admin → Stats shows them: the deploy workflow fetches the numbers every hour with the `GOATCOUNTER_API_KEY` secret (`tools/goatcounter_stats.py`) and publishes them as `/admin/stats.json`, so no key is needed in the browser. Stats include views, hours, pages, referrers, campaigns, locations, languages, browsers, systems, devices and events, with drill-downs. That file is public, like a public stats page |
| `/search?q=` server search | Client-side Pagefind search with the same result layout |
| `/search?updated-max=…` pagination | Redirected by script to the matching `/page/N/`; label pages ignore `updated-max` and show page 1 |
| Label URLs containing `/ : ? "` (128 labels, ~140 posts) | Served at `/search/label/_/<id>/`; the old URL reaches it through the 404 page's redirect (browsers follow it; crawlers see a 404) |
| Trailing-slash post URLs (`/x.html/`) | Redirected by the 404 page |
| `/feeds/posts/default` served as `application/atom+xml` | Same Atom content, but GitHub Pages sets file types by extension, so this extension-less path is sent as `application/octet-stream`. Feed readers read it; a browser opening the link downloads it. `/atom.xml` has the correct type. Query options (`?alt=rss`, `max-results`) are ignored |
| Case-insensitive label search | Labels differing only in case (Hardware/hardware, …) share one page |
| Draft privacy | Drafts are files in the public repository. Use Netlify with a private repository if that matters |
| Email subscription (FeedBurner/follow.it) | The "Subscribe" link to follow.it in the menu still works. Free options: follow.it, Buttondown free tier, Mailchimp free tier (RSS-to-email). Nothing paid is enabled |
| Server-side redirects | Redirect pages (`<meta refresh>` + canonical) and the 404 script |
| Rendering every label in the Labels widget, alphabetically | The first labels are in the HTML; the rest are loaded from `/labels.json` (same markup). Order: the category labels in `data/featuredlabels.json` first (Admin → Layout → Featured labels), then all others alphabetically, ignoring case, accents and leading spaces |
