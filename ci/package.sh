#!/usr/bin/env bash
set -euo pipefail
root=$(pwd)
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
version=$(dpkg-parsechangelog -SVersion)
upstream=${version%-*}
arch=$(dpkg --print-architecture)
git archive --format=tar --prefix="rptadv-sip-adapter-$upstream/" HEAD > "$stage/source.tar"
# Reuse the same checked-out source for the native build; source archives exclude
# the generated artifacts and the Debian quilt orig tarball excludes debian/.
mkdir "$stage/orig"
tar -xf "$stage/source.tar" -C "$stage/orig" --exclude='*/debian'
tar czf "$stage/rptadv-sip-adapter_${upstream}.orig.tar.gz" -C "$stage/orig" .
tar -xf "$stage/source.tar" -C "$stage"
cd "$stage/rptadv-sip-adapter-$upstream"
dpkg-buildpackage -us -uc
runtime="$stage/librptadv-sip-adapter2_${version}_${arch}.deb"
dev="$stage/librptadv-sip-adapter-dev_${version}_${arch}.deb"
bash ci/verify-package.sh "$runtime" "$dev"
mkdir -p "$root/build/packages"
cp "$runtime" "$dev" "$root/build/packages/"
if [[ $arch == amd64 ]]; then
    cp "$stage/"*.{dsc,tar.gz,tar.xz} "$root/build/packages/"
fi
