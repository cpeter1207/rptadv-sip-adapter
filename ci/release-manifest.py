"""Describe the tagged Debian source and verified ARM64 packages for archive and image intake."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path


def asset(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"sha256": digest, "url": prefix + path.name}


output, repository, tag = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
prefix = f"https://github.com/{repository}/releases/download/{tag}/"
source = asset(output / f"{tag}-debian-source.tar.gz")
entries = []
for path in sorted((output / "sip-packages-arm64").glob("*.deb")):
    package, version, architecture = (
        subprocess.check_output(["dpkg-deb", "-f", path, field], text=True).strip()
        for field in ("Package", "Version", "Architecture")
    )
    entries.append(
        {
            "package": package,
            "version": version,
            "architecture": architecture,
            "source": repository,
            **asset(path),
        }
    )
(output / "release-manifest.json").write_text(
    json.dumps(
        {"repository": repository, "tag": tag, "sources": {repository: source}, "packages": entries},
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
