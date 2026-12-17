#!/usr/bin/env bash
# Prepare assets only from the two downloaded native artifacts.
set -euo pipefail
test "$#" = 3
packages=$1 repository=$2 tag=$3
version=$(dpkg-parsechangelog -SVersion)
upstream=${version%-*}
test "$tag" = "v${upstream/\~/-}"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(~[a-z0-9]+)?-[0-9]+$ ]]
normalized=${version/\~/.}
for arch in amd64 arm64; do
    for package in librptadv-sip-adapter2 librptadv-sip-adapter-dev; do
        asset="$packages/sip-packages-$arch/${package}_${version}_${arch}.deb"
        test "$(dpkg-deb -f "$asset" Package)" = "$package"
        test "$(dpkg-deb -f "$asset" Architecture)" = "$arch"
        test "$(dpkg-deb -f "$asset" Version)" = "$version"
        target="$packages/sip-packages-$arch/${package}_${normalized}_${arch}.deb"
        if [[ "$asset" != "$target" ]]; then
            test ! -e "$target" && test ! -L "$target"
            mv -- "$asset" "$target"
        fi
    done
    test "$(find "$packages/sip-packages-$arch" -maxdepth 1 -type f -name '*.deb' | wc -l)" = 2
done
# Keep the original names inside the archive: the .dsc refers to its
# companion tarballs by their original Debian filenames, including tildes.
tar -czf "$packages/$tag-debian-source.tar.gz" -C "$packages/sip-packages-amd64" -- \
    "rptadv-sip-adapter_${version}.dsc" \
    "rptadv-sip-adapter_${upstream}.orig.tar.gz" \
    "rptadv-sip-adapter_${version}.debian.tar.xz"
python3 ci/release-manifest.py "$packages" "$repository" "$tag"
