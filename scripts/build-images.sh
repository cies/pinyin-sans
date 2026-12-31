#!/usr/bin/env bash
# Renders the cards of documentation/specimen.html to documentation/images/<card>.png.
# Needs Chromium (or set CHROMIUM=/path/to/chrome), ImageMagick 7, a Chinese sans
# such as Noto Sans CJK SC, and a network connection (IBM Plex Sans, for the
# comparisons). If a font is missing, a black warning appears across the hero image.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
browser="${CHROMIUM:-chromium}"
scale=2
# In page order: four in the first column, the rest in the second. Heights match the CSS in specimen.html.
cards=(hero:560 compare:800 tones:600 poem:800 text:846 weights:860 glyphs:796 french:640 alternates:380)

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

crops=()
x=0 y=0 tallest=0
for i in "${!cards[@]}"; do
  if (( i == 4 )); then x=1200 y=0; fi
  name="${cards[i]%:*}" height="${cards[i]#*:}"
  crops+=("(" -clone 0 -crop "$((1200 * scale))x$((height * scale))+$((x * scale))+$((y * scale))" +repage
          -write "$root/documentation/images/$name.png" +delete ")")
  y=$((y + height))
  if (( y > tallest )); then tallest=$y; fi
done

# One browser launch captures the whole page; the crops are cheap.
timeout 60 "$browser" --headless=new --disable-gpu --hide-scrollbars \
  --no-first-run --disable-extensions --disable-sync --disable-component-update \
  --disable-background-networking \
  --allow-file-access-from-files --user-data-dir="$tmp/profile" \
  --force-device-scale-factor="$scale" --window-size="2400,$tallest" \
  --virtual-time-budget=3000 --screenshot="$tmp/page.png" \
  "file://$root/documentation/specimen.html#capture" 2>"$tmp/log" \
  || { cat "$tmp/log" >&2; exit 1; }

magick "$tmp/page.png" -strip "${crops[@]}" null:
printf 'documentation/images/%s.png\n' "${cards[@]%:*}"
