#!/usr/bin/env bash
# The GitHub Pages site, built from the release tags: <out>/<tag>/<domain>/<probe>.cwl for every tag
# vMAJOR.MINOR.PATCH, as committed in that tag, plus an index. A Pages deployment replaces the whole site,
# so every release rebuilds it from all tags; tags never move, so neither does a published file.
#
#   scripts/build-pages.sh [out]    # default: _site
set -euo pipefail

out=${1:-_site}
rm -rf "$out"
mkdir -p "$out"
tags=$(git tag --list | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V -r || true)

{
    echo '<!doctype html><meta charset="utf-8"><title>Parametric dependency probes</title>'
    echo '<h1>Parametric dependency probes</h1>'
    echo '<p>Releases of <a href="https://github.com/dfg-sos/parametric-dependency-probes">dfg-sos/parametric-dependency-probes</a>.'
    echo 'A released file never changes.</p>'
    for tag in $tags; do
        probes=$(git ls-tree -r --name-only "$tag" | grep -E '^[^./][^/]*/[^/]+\.cwl$' || true)
        [ -n "$probes" ] || continue
        mkdir -p "$out/$tag"
        git archive "$tag" $probes | tar -x -C "$out/$tag"
        echo "<h2>$tag</h2><ul>"
        for probe in $probes; do
            echo "<li><a href=\"$tag/$probe\">$tag/$probe</a></li>"
        done
        echo '</ul>'
    done
} >"$out/index.html"
