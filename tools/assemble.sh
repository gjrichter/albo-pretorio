#!/bin/sh
# Assemble the site: the page (web/) next to the data (data/). Used by the deploy workflow and for local viewing.
# /cratere/ and /ascoli/ keep working as redirects to the single page.
set -e
cd "$(dirname "$0")/.."
rm -rf site && mkdir site
cp -R web/. site/
cp -R data site/data
for p in cratere ascoli; do
  mkdir -p site/$p
  printf '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=../?set=%s"><a href="../?set=%s">Albo pretorio</a>' "$p" "$p" > site/$p/index.html
done
echo "site/ ready"
