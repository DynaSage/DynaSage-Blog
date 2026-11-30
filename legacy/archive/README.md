# Archive

Files the blog no longer uses, moved here on 2026-11-30. Nothing here is built, published or run.

| Folder | What is in it | Where it was |
|---|---|---|
| `blogger-import-tools/` | The scripts that built this site from the Blogger export: `migrate.py`, `theme_extract.py`, `build_layouts.py`, `build_layout_data.py`, `relabel.py` | `tools/` |
| `link-checker/` | `verify_urls.py` and `url-map.csv`: every old Blogger address and the script that checks them | `tools/`, main folder |
| `reports/` | `migration-report.json`: summary of the move from Blogger | main folder |
| `docs/` | `SUSPENSION-RISKS.md` | `docs/` |
| `media-site-starter/` | Starter files for the `DynaSage/media` repository | `tools/media-repo/` |
| `unused-assets/theme/` | `googleapis.js`: an old copy of the Blogger theme | `static/blogfiles/` |
| `unused-assets/post-images/` | Two identical pictures no post uses | `static/images/blogger/` |
| `unused-assets/brand/` | `Google-cursor.png` | `static/brand/Optimised/` |
| `config/` | `CNAME`: second copy (the one in use is `static/CNAME`) | main folder |
| `macos-files/` | Two `.DS_Store` files | main folder, `.github/` |

The scripts find the repository from their own place, two levels up, so copy one back to its old folder before running it.
`migrate.py` rewrites `content/posts`; `build_layouts.py` and `theme_extract.py` overwrite the templates and styles.
