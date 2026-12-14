#!/bin/sh
# Checks every skills/<name>/SKILL.md against the Agent Skills format:
# frontmatter present, name equals the folder name (lowercase letters, digits, hyphens),
# description present and at most 1024 characters.
set -eu
cd "$(dirname "$0")/.."

status=0
for dir in skills/*/; do
  dir=${dir%/}
  f="$dir/SKILL.md"
  if [ ! -f "$f" ]; then echo "$dir: no SKILL.md"; status=1; continue; fi
  if [ "$(head -n 1 "$f")" != "---" ]; then echo "$f: no frontmatter"; status=1; continue; fi
  fm=$(awk 'NR == 1 { next } /^---$/ { exit } { print }' "$f")
  name=$(printf '%s\n' "$fm" | sed -n 's/^name: *//p')
  desc=$(printf '%s\n' "$fm" | sed -n 's/^description: *//p')
  want=$(basename "$dir")
  [ "$name" = "$want" ] || { echo "$f: name is '$name', should be '$want'"; status=1; }
  printf '%s' "$name" | grep -Eq '^[a-z0-9]+(-[a-z0-9]+)*$' || { echo "$f: name must be lowercase letters, digits and hyphens"; status=1; }
  [ -n "$desc" ] || { echo "$f: description missing"; status=1; }
  len=$(printf '%s' "$desc" | wc -m | tr -d ' ')
  [ "$len" -le 1024 ] || { echo "$f: description is $len characters (max 1024)"; status=1; }
done

[ "$status" -eq 0 ] && echo "skills ok"
exit "$status"
