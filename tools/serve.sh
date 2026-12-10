#!/bin/sh
# Develop the page locally: serve web/ + data/ over http (fetch() needs http, not file://).
# site/ holds symlinks, so an edit in web/ or a new data/*.json shows on the next browser reload - no rebuild, no scrape.
# (tools/assemble.sh makes real copies; that is what the deploy workflow uses.)
set -e
cd "$(dirname "$0")/.."
rm -rf site && mkdir site
for f in web/*; do ln -s "../$f" "site/$(basename "$f")"; done
ln -s ../data site/data
for p in cratere ascoli; do
  mkdir -p site/$p
  printf '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=../?set=%s">' "$p" > site/$p/index.html
done
echo "http://localhost:${PORT:-8000}/?set=cratere   (also ?set=ascoli)"
exec python3 -m http.server "${PORT:-8000}" -d site
