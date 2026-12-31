"""Open a page that an agent serves in a browser outside its fence, and bring back what it looks like.

    python3 page.py <request> <the fence, as JSON> <the owner's command> ...

It runs in the folder of the job. What lies there was written by strangers, so it is read and written from behind the fence alone, and only an address on
this computer is opened. The command gets the address, the width, the file for the picture and, if there is one, a script to run in the page first.
"""
import json
import pathlib
import re
import signal
import subprocess
import sys
import tempfile

HERE = re.compile(r"http://(?:127\.0\.0\.1|localhost):\d{2,5}(?:/[^\s\"'<>\\]*)?")


def main(at, fence, *command):
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that the command ends with it
    inside = lambda line, **more: subprocess.run([*json.loads(fence), "/bin/sh", "-c", line, at], stdout=subprocess.PIPE, **more).stdout
    address, width, steps = (inside('head -c 200000 "$0.page"').decode("utf-8", "replace").split("\n", 2) + ["", ""])[:3]
    if not HERE.fullmatch(address) or not re.fullmatch(r"[1-9]\d{2,3}", width):
        sys.exit("page takes an address on this computer and a width: page http://127.0.0.1:8123/docs/ 390")
    with tempfile.TemporaryDirectory() as temp:
        picture, script = (pathlib.Path(temp) / name for name in ("page.png", "steps.js"))
        script.write_text(steps, encoding="utf-8")
        done = subprocess.run([*command, address, width, str(picture), *([str(script)] if steps.strip() else [])], capture_output=True, text=True, errors="replace")
        if done.returncode:
            sys.stderr.write((done.stderr + done.stdout)[-600:])
            sys.exit(done.returncode)
        said = done.stdout
        if picture.exists():
            inside('cat > "$0.png"', input=picture.read_bytes())
            said = f"{said.rstrip()}\nPicture of the whole page: {at}.png\n"
    inside('cat > "$0.out"; echo 0 > "$0.part"; mv "$0.part" "$0.end"', input=said.encode())


if __name__ == "__main__":
    main(*sys.argv[1:])
