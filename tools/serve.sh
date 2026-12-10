#!/bin/sh
# View the page locally: assemble site/ and serve it (fetch() needs http, not file://).
set -e
"$(dirname "$0")/assemble.sh"
cd "$(dirname "$0")/../site"
echo "http://localhost:8000/?set=cratere"
python3 -m http.server 8000
