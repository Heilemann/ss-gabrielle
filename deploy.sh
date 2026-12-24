#!/bin/sh
# Builds site/ from the viewer's own files and puts it on Cloudflare. ./deploy.sh --dry-run stops short of uploading.
set -e
cd "$(dirname "$0")"
rm -rf site; mkdir -p site/textures site/sounds site/room
cp viewer.js sea.js sea-common.js weather.js water.js wires.js walk.js drive.js sound.js light.js stand.js light.json light.webp labels.json nav.json site/
cp textures/ensign.jpg textures/expedition.jpg textures/icon.png site/textures/
cp sounds/* site/sounds/
cp room/*.webp room/*.json site/room/
gzip -9 -n -c room/room.glb > site/room/room.glb.gz
gzip -9 -n -c gabrielle.glb > site/gabrielle.glb.gz
sed -e 's/<html lang="en">/<html lang="en" data-model="gabrielle.glb.gz">/' -e 's/<title>.*<\/title>/<title>SS Gabrielle<\/title>/' -e 's/<meta name="claude:search"/<meta name="description"/' -e 's/<\/head>/<link rel="icon" href="textures\/icon.png"><\/head>/' index.html > site/index.html
grep -q 'data-model=' site/index.html
cat > site/_headers <<'H'
/*
  X-Robots-Tag: noindex, nofollow
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
  X-Frame-Options: SAMEORIGIN
  Cache-Control: no-cache
H
npx --yes wrangler@4.173.1 deploy --config wrangler.jsonc --message "SS Gabrielle $(git rev-parse --short HEAD)" "$@"
