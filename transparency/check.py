"""Verify an exported registry snapshot against an independently held checkpoint."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"pki"))
from journal import Journal

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("snapshot", type=Path)
parser.add_argument("checkpoint",type=Path)
args = parser.parse_args()
if not args.snapshot.is_dir():
    parser.error("missing snapshot")
pin = args.checkpoint.read_text().strip()
if len(pin) != 64:
    parser.error("expected a 64-character checkpoint")
journal = Journal(args.snapshot,pin)
for row in journal.events:
    if row["kind"] in ("ALERT","denied"):
        print(row["sequence"],row["kind"],row["reason"])
print("Verified through",len(journal.events),journal.head)
