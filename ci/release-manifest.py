"""Describe the previously checked ARM64 packages for signed archive intake."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

output, repository, tag = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
prefix = f"https://github.com/{repository}/releases/download/{tag}/"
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
            "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest(),
            "url": prefix + path.name,
        }
    )
(output / "release-manifest.json").write_text(
    json.dumps(
        {"repository": repository, "tag": tag, "sources": [repository], "packages": entries},
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
