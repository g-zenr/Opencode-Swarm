"""Run a check on explicitly selected committed files in a local Linux container."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from evidence import require
from quality import git


def export(root, files):
    commit = git("rev-parse", "HEAD").decode().strip()
    for name in files:
        parts = name.lower().split("/")
        require(re.fullmatch(r"[a-zA-Z0-9_./-]+", name) and not name.startswith("-")
                and all(p and not p.startswith(".") for p in parts)
                and Path(name).suffix.lower() not in {".key", ".pem", ".p12", ".pfx", ".env"},
                "expected an explicit non-private file")
        entry = git("--literal-pathspecs", "ls-tree", "-z", commit, "--", name)
        require(entry.startswith((b"100644 blob ", b"100755 blob ")), "expected a committed regular file")
        blob = entry.split(b"\t")[0].split()[2].decode()
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(git("cat-file", "blob", blob))
        path.chmod(0o444)
    return commit


def command(root, image, args):
    require(re.fullmatch(r"[a-z0-9./_-]+@sha256:[0-9a-f]{64}", image) and not image.startswith("-"),
            "pin a local image by digest")
    require(args and args[0] != "--" and "," not in str(root), "missing command or invalid mount")
    return ["docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
            "--memory=512m", "--pids-limit=64", "--cpus=1", "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
            "--mount", f"type=bind,src={root},dst=/work,readonly", "--workdir=/work", image, *args]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--file", action="append", required=True)
    parser.add_argument("argv", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "source"
        root.mkdir()
        print("Testing commit", export(root, args.file), flush=True)
        cmd = command(root, args.image, args.argv[1:] if args.argv[:1] == ["--"] else args.argv)
        cid = Path(temp) / "id"
        try:
            return subprocess.run([*cmd[:2], "--cidfile", str(cid), *cmd[2:]],
                                  stdin=subprocess.DEVNULL, timeout=300).returncode
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if cid.exists():
                subprocess.run(["docker", "rm", "-f", cid.read_text().strip()], timeout=30)
            raise


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
