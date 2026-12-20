# RPT Advanced SIP adapter

This library owns the existing SIP/Sofia ABI used by the RPT Advanced
Phone gateway. It installs no service and has no controller dependency.
The runtime installs the existing SONAME in the standard multiarch
library directory; the development package has its own include directory.
Neither file replaces the previous controller's installed copy.

The adapter and its synthetic registration, incoming and outgoing call
fixtures were carried unchanged from RPT Advanced alpha36
(`99c1867b09d128dabc4f537d0800fa6df7381622`). Use exact Sofia 1.13.19
development/runtime inputs and run all network fixtures on isolated
loopback only. No account is required.

## Release checks

Hosted native Debian 13 jobs use the USBRadioPlus trixie archive public
signing key (fingerprint A0D5A79E0F5C45E9E63679950951502BAC795E55).
The exact runtime and development packages for Sofia 1.13.19-0 must
match the signed APT index and the pinned SHA-256 values in
`ci/sofia.sha256`. The package job runs the existing wire fixtures and
verifies the staged header, ELF SONAME, Sofia dependency and C descriptor
entry point. Run the fixtures on an isolated loopback host.

The required coverage check preserves alpha36's per-source strict
Rust line and branch checks, with union across LLVM objects. The
separate mixed-language diagnostic measured 85% native C lines and
69% native C branches; it is not an inherited SIP release gate.

A push to main runs static checks only. The full native suite and
packages come from a same-repository pull request. Tag the exact merge
on main before its native artifacts expire. The release refuses a
different Git tree, a stale artifact, or a missing PR proof; refresh and
retest the PR against main rather than releasing untested changes.

Each release manifest links the ARM64 packages to the tagged
`<tag>-debian-source.tar.gz` archive and records its SHA-256 digest.
The archive includes the Debian source descriptor, original tarball and
packaging changes. The SD image builder checks that the URLs
for the packages and source point to the same release.

GitHub can return an empty pull request list on an Actions run after
merge. The release looks up the merged pull request from the tagged
commit and matches its exact head and branch to the successful run.
Both native jobs, the static checks and the required gate must pass on
that attempt. The two package receipts must agree on the pull request,
run, attempt and checkout. The tested and tagged commits must have the
same ordered parents and tree. Any conflicting association stops release.
