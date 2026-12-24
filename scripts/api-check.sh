#!/bin/sh
set -eu
prior=$(mktemp -d)
trap 'rm -rf "$prior"' EXIT
cp -R frontend/openapi.json frontend/src/generated "$prior"
make api-generate
diff -u "$prior/openapi.json" frontend/openapi.json
diff -ru "$prior/generated" frontend/src/generated
