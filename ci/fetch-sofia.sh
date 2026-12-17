#!/usr/bin/env bash
set -euo pipefail
test "$#" = 1
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) exit 2 ;; esac
root=$(cd -- "$(dirname -- "$0")" && pwd)
dest=$(realpath -m -- "$1")
mkdir -p -- "$dest"
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
chmod 0755 "$work"
mkdir "$work/lists"
key="$work/archive.gpg"
install -m644 "$root/usbradioplus-archive.gpg" "$key"
printf 'deb [arch=%s signed-by=%s] https://cpeter1207.github.io/USBRadioPlus trixie main\n' "$arch" "$key" > "$work/archive.list"
args=(-o "Dir::Etc::sourcelist=$work/archive.list"
      -o "Dir::Etc::sourceparts=-"
      -o "Dir::State::lists=$work/lists")
apt-get "${args[@]}" update
cd "$work"
apt-get "${args[@]}" download libsofia-sip-ua0=1.13.19-0 libsofia-sip-ua-dev=1.13.19-0
grep "_${arch}\\.deb$" "$root/sofia.sha256" | sha256sum --strict -c -
install -m644 -- ./*.deb "$dest/"
