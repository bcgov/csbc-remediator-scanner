"""Fetch only the pinned official Copilot CLI binary at image-build time."""
import base64
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
from urllib.request import urlopen

VERSION = "1.0.106"
PACKAGES = {
    "amd64": ("linux-x64", "tX4ctlo5MFEpjapCccNjxPLaEkM31VAC4smbVIM6N7MDY/OrfENmKMPU8yp3JWwsLO74dBucztp9VOcQtYK8YQ=="),
    "arm64": ("linux-arm64", "xnWkKd31o5voYzP2M3KYKUezRY02lRfpQxGnDlvP67TTIi/eJR3qasLlB/GLtvoi4UEkc7uFd9wiNC6iMSflBA=="),
}
archive_limit = 220 * 1024 * 1024
binary_limit = 256 * 1024 * 1024
package, expected = PACKAGES[sys.argv[1]]
url = f"https://registry.npmjs.org/@github/copilot-{package}/-/copilot-{package}-{VERSION}.tgz"
with tempfile.TemporaryFile() as downloaded:
    digest = hashlib.sha512()
    size = 0
    with urlopen(url, timeout=120) as response:
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            if size > archive_limit:
                raise SystemExit("Copilot archive exceeds the size limit")
            digest.update(chunk)
            downloaded.write(chunk)
    if base64.b64encode(digest.digest()).decode() != expected:
        raise SystemExit("Copilot archive failed its pinned integrity check")
    downloaded.seek(0)
    with tarfile.open(fileobj=downloaded, mode="r:gz") as archive:
        member = archive.getmember("package/copilot")
        if not member.isfile() or member.size > binary_limit:
            raise SystemExit("Copilot archive has an invalid executable")
        with archive.extractfile(member) as source, Path("/tmp/copilot").open("wb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
        license_member = archive.getmember("package/LICENSE.md")
        if not license_member.isfile() or license_member.size > 256 * 1024:
            raise SystemExit("Copilot archive has an invalid license file")
        with archive.extractfile(license_member) as source, Path("/tmp/copilot-LICENSE.md").open("wb") as output:
            shutil.copyfileobj(source, output, length=64 * 1024)
Path("/tmp/copilot").chmod(0o755)
