#!/usr/bin/env bash
# install_fonts.sh -- put the build's fonts where the artwork generators look for them (needs root, or edit the paths).
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
install -d /usr/share/fonts/truetype/google-fonts /usr/share/fonts/truetype/dejavu /usr/share/fonts/opentype/inter \
           /usr/share/texmf/fonts/opentype/public/tex-gyre
cp "$HERE"/fonts/google-fonts/*.ttf /usr/share/fonts/truetype/google-fonts/
cp "$HERE"/fonts/dejavu/*.ttf /usr/share/fonts/truetype/dejavu/
cp "$HERE"/fonts/inter/*.otf /usr/share/fonts/opentype/inter/
cp "$HERE"/fonts/tex-gyre/*.otf /usr/share/texmf/fonts/opentype/public/tex-gyre/
command -v fc-cache >/dev/null && fc-cache -f >/dev/null || true
echo "fonts installed"
