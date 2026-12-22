#!/usr/bin/env bash
# Copies the listener files to ESPHome Device Builder in Home Assistant.
# With no option it only shows what would change. Add --apply to copy.
# Never copies secrets.yaml, and never installs anything on a listener.
set -euo pipefail
cd "$(dirname "$0")"

host=${BUILDER_HOST:-home-assistant.viking.org}
dest=/config/esphome
files=(
  smoke-listener-upstairs.yaml
  smoke-listener-downstairs.yaml
  common/smoke-listener-base.yaml
  components/alarm_listener/*.py
  components/alarm_listener/*.h
  components/alarm_listener/*.cpp
)

case ${1:-} in
  "" | --apply) ;;
  *) echo "usage: $0 [--apply]" >&2; exit 2 ;;
esac

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

changed=0
for file in "${files[@]}"; do
  # A missing file is fine; any other failure (such as no connection) stops here.
  # shellcheck disable=SC2029
  ssh "$host" "if [ -e '$dest/$file' ]; then cat '$dest/$file'; fi" </dev/null >"$tmp/file"
  if ! diff -u --label "builder/$file" --label "repo/$file" "$tmp/file" "$file"; then
    changed=1
  fi
done

if [[ $changed == 0 ]]; then
  echo "The Builder already matches this repo."
elif [[ ${1:-} == --apply ]]; then
  COPYFILE_DISABLE=1 tar --no-xattrs -cf - "${files[@]}" | ssh "$host" "tar -xof - -C $dest"
  echo "Copied. Nothing was installed on a listener."
else
  echo "Nothing copied. Check the lines marked '-' aren't edits you want to keep,"
  echo "then run: $0 --apply"
fi
