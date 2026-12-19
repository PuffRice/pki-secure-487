"""Check the Git index before publishing. Print filenames only."""
import re
import subprocess
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git", *args])

bad = []
paths = git("ls-files","-z").decode().strip("\0").split("\0")
for name in paths:
    if name in ["AGENTS.md","local_instructions","human-involvement.md","integration fixes.md"]:
        bad.append(name)
        continue
    raw = git("show",":"+name)
    if (Path(name).suffix.lower() in (".key",".pfx",".p12",".db",".sqlite",".jks",".pass") or
        re.search(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|gh[pousr]_[a-zA-Z0-9]{36,}|AKIA[A-Z0-9]{16}",raw)):
        bad.append(name)
if bad:
    raise SystemExit("Review before release: "+", ".join(bad))
print("PASS",len(paths),"indexed paths. Checked private-key markers, selected key/database extensions, local filenames and common token patterns.")
