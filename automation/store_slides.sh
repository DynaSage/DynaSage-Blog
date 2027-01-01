#!/bin/bash
# Put new carousel slides on the branch "slides" of the media repo, beside those of the last days with one.
# The branch is always a single commit, so the old slides are really gone.
#   store_slides.sh <repository> <folder with YYYY-MM-DD/...jpg> <empty work folder>
set -e
repo=$1 new=$2 work=$3
rm -rf "$work"
git init -q -b slides "$work"
git -C "$work" remote add origin "$repo"
if git -C "$work" fetch -q --depth 1 origin slides 2>/dev/null; then
  git -C "$work" checkout -q FETCH_HEAD -- . || true
fi
cp -R "$new"/. "$work"/
# keep the four newest days
(cd "$work" && ls -d 20[0-9][0-9]-[0-9][0-9]-[0-9][0-9] | sort -r | tail -n +5 | while read -r day; do rm -rf "./$day"; done)
git -C "$work" add -A
git -C "$work" -c user.name="dynasage-automation" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -q -m "initial commit" -m "Slides of Instagram carousels"
for i in 1 2 3; do
  git -C "$work" push -q --force origin slides && exit 0
  sleep 3
done
exit 1
