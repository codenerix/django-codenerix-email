#!/usr/bin/env bash
# The wheel in dist/ must ship exactly the tracked files of the package: this
# catches missing package data and stray files (caches, untracked files) alike.
# Used by `make build-check` and by .github/workflows/release.yml.
set -euo pipefail

pkg=codenerix_email

shopt -s nullglob
wheels=(dist/*.whl)
if [ "${#wheels[@]}" -ne 1 ]; then
    echo "ERROR: expected one wheel in dist/, found ${#wheels[@]}"
    exit 1
fi

# "-" lines: tracked but missing from the wheel; "+" lines: in the wheel but not tracked
if ! diff -u --label "git ls-files $pkg" --label "${wheels[0]}" \
    <(git ls-files "$pkg" | LC_ALL=C sort) \
    <(unzip -Z1 "${wheels[0]}" | grep -v '\.dist-info/' | LC_ALL=C sort); then
    echo "ERROR: the wheel does not ship exactly the tracked files of $pkg"
    exit 1
fi

echo "OK: the wheel ships the $(git ls-files "$pkg" | wc -l) tracked files of $pkg"
