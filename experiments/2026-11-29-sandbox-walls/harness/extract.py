# Existing tool: GNU tar (https://www.gnu.org/software/tar/): has no byte offset into a raw disk and skips existing files silently instead of refusing.
"""Unpack a run's output disk (a tar stream the guest wrote) into <run>-out/ without root; refuses to overwrite.

Usage: python3 -I extract.py <run name>     then: python3 -I summarize.py <run name>-out
"""
import os
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = sys.argv[1] if len(sys.argv) == 2 and sys.argv[1].isalnum() else sys.exit(__doc__)
dest = os.path.join(HERE, RUN + "-out")
os.mkdir(dest)
with tarfile.open(os.path.join(HERE, RUN + ".out.img"), mode="r:") as tar:
    tar.extractall(dest, filter="data")
count = sum(len(files) for _, _, files in os.walk(dest))
print(dest.removeprefix(HERE + "/"), "files", count)
