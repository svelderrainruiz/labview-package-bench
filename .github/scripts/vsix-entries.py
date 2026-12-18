#!/usr/bin/env python3
"""List the entries of a zip archive (a .vsix package is one): the CRC-32 and the name of every entry, one
entry per line, in the order of the archive's directory. A name is printed as it is, spaces included.
Usage: vsix-entries.py <archive>. Exit 1 when the file is not a zip archive; exit 2 when the argument is missing."""
import sys
import zipfile

if len(sys.argv) != 2:
    print("usage: vsix-entries.py <archive>", file=sys.stderr)
    sys.exit(2)
try:
    with zipfile.ZipFile(sys.argv[1]) as archive:
        for entry in archive.infolist():
            print(f"{entry.CRC:08x} {entry.filename}")
except zipfile.BadZipFile as error:
    print(f"{sys.argv[1]}: not a zip archive: {error}", file=sys.stderr)
    sys.exit(1)
