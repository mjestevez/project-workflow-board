"""Opt-in adapter for the isolated Gradle/Tomcat worktree deployment."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import zipfile


WAR = Path("backend/build/libs/ROOT.war")
WEBAPPS = "/usr/local/tomcat/webapps"


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def sources():
    """Track local worktree edits, including new, uncommitted sources."""
    result = hashlib.sha256()
    paths = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                                     "--", "backend", ":(exclude)backend/src/test*"])
    for name in sorted(paths.split(b"\0")):
        path = Path(os.fsdecode(name))
        if name and path.is_file() and not path.is_symlink():
            result.update(name + b"\0" + digest(path).encode())
    return result.hexdigest()


def expected(war):
    with zipfile.ZipFile(war) as archive:
        return {name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()
                if not name.endswith("/") and (name == "WEB-INF/web.xml" or name.startswith("WEB-INF/classes/"))}


def deployed(project, war):
    containers = subprocess.check_output(
        ["docker", "ps", "-q", "--filter", "label=com.docker.compose.project=" + project,
         "--filter", "label=com.docker.compose.service=tomcat"], text=True).split()
    if len(containers) != 1:
        return False
    output = subprocess.check_output(
        ["docker", "exec", containers[0], "sh", "-ec",
         f"cd {WEBAPPS}/ROOT && sha256sum ../ROOT.war && "
         "if test -f WEB-INF/web.xml; then sha256sum WEB-INF/web.xml; fi; "
         "find WEB-INF/classes -type f -exec sha256sum {} +"], text=True)
    actual = {}
    for line in output.splitlines():
        checksum, name = line.split("  ", 1)
        actual[name] = checksum
    files = expected(war)
    return bool(files) and actual == {"../ROOT.war": digest(war), **files}


def main():
    home = Path(os.environ["WORKFLOW_INTEGRATION_STATE"])
    project = os.environ["WORKFLOW_INTEGRATION_PROJECT"]
    stamp = home / "build.identity"
    current = sources()
    if sys.argv[1] == "identity":
        return int(not (WAR.is_file() and stamp.is_file()
                        and stamp.read_text() == current + " " + digest(WAR)
                        and deployed(project, WAR)))
    if sys.argv[1:] != ["start", "bash", "web/tools/worktree-integration.sh", "start"]:
        raise ValueError("Unexpected integration command")
    # Gradle handles incremental compilation. Invalidate only the worktree's deployment
    # marker so Compose also recreates a healthy container with stale expanded classes.
    subprocess.run(["./gradlew", "bootWar", "--console=plain", "-Pkotlin.daemon.jvmargs=-Xmx1536m",
                    "--max-workers=2"], cwd="backend", check=True)
    (home / "war.sha256").unlink(missing_ok=True)
    subprocess.run(sys.argv[2:], check=True)
    stamp.write_text(current + " " + digest(WAR))
    return 0


if __name__ == "__main__":
    sys.exit(main())
