#!/usr/bin/env bash
set -euo pipefail
test "$#" = 2
runtime=$1 dev=$2
version=$(dpkg-deb -f "$runtime" Version)
arch=$(dpkg --print-architecture)
multiarch=$(dpkg-architecture -qDEB_HOST_MULTIARCH)
test "$(dpkg-deb -f "$runtime" Package)" = librptadv-sip-adapter2
test "$(dpkg-deb -f "$dev" Package)" = librptadv-sip-adapter-dev
test "$(dpkg-deb -f "$dev" Version)" = "$version"
test "$(dpkg-deb -f "$runtime" Architecture)" = "$arch"
test "$(dpkg-deb -f "$dev" Architecture)" = "$arch"
test "$(dpkg-deb -f "$dev" Depends)" = "librptadv-sip-adapter2 (= $version)"
dpkg-deb -f "$runtime" Depends | grep -F 'libsofia-sip-ua0 (>= 1.13.19)'
root=$(mktemp -d)
trap 'rm -r -- "$root"' EXIT
for package in "$runtime" "$dev"; do
    dpkg-deb -x "$package" "$root"
done
lib="$root/usr/lib/$multiarch"
header="$root/usr/include/rptadv-sip-adapter"
test "$(readlink "$lib/librptadv_sip_adapter.so")" = librptadv_sip_adapter.so.2
cmp "$header/rptadv_sip_adapter.h" rust/sip-adapter/include/rptadv_sip_adapter.h
readelf -d "$lib/librptadv_sip_adapter.so.2" | grep -F 'Library soname: [librptadv_sip_adapter.so.2]'
readelf -d "$lib/librptadv_sip_adapter.so.2" | grep -F 'Shared library: [libsofia-sip-ua.so.0]'
printf '%s\n' '#include <rptadv_sip_adapter.h>' \
    'int main(void) { return rptadv_sip_adapter_descriptor_v2() == 0; }' \
    | cc -x c - -I"$header" -L"$lib" -lrptadv_sip_adapter -o "$root/check-abi"
LD_LIBRARY_PATH="$lib:${LD_LIBRARY_PATH:-}" "$root/check-abi"
