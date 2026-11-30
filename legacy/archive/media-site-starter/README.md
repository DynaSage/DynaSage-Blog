# DynaSage media

Static files for [blog.dynasage.com](https://blog.dynasage.com), served by GitHub Pages at
`https://dynasage.github.io/media/`. Kept separate so they do not count against the blog
site's 1 GB GitHub Pages limit.

| Path | What | Written by |
|---|---|---|
| `uploads/YYYY/MM/*.webp` | Images inserted in posts | Blog admin → editor → Image |
| `pagefind/` (branch `search`) | Search index | Blog build (GitHub Actions), replaced on every deploy |

Do not delete files under `uploads/`: posts link to them.
