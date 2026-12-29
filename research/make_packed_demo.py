"""Make a SAFE packed-looking copy of a benign PE for demos and tests.

It does what a packer does to the static picture, without packing any code:
renames sections to UPX0/UPX1/UPX2, empties UPX0 on disk while keeping it
executable and writable, and overwrites the code section's bytes with random
data (entropy close to 8). The result cannot run and is not malware; it only
LOOKS packed to static analysis.

    python research/make_packed_demo.py samples_demo/launcher-64.exe samples_demo/launcher-64-packed-demo.exe
"""
import os
import sys

import pefile

SCN_EXEC, SCN_READ, SCN_WRITE, SCN_CODE = 0x20000000, 0x40000000, 0x80000000, 0x20


def make_bytes(raw: bytes, seed: int = 7) -> bytes:
    """Return a packed-looking copy of a PE given as bytes (nothing is written to disk)."""
    pe = pefile.PE(data=raw)
    data = bytearray(raw)
    rnd = __import__("random").Random(seed)
    names = [b"UPX0", b"UPX1", b"UPX2"]
    for i, sec in enumerate(pe.sections):
        if i < 3:
            sec.Name = names[i].ljust(8, b"\x00")
        if i == 1 and sec.SizeOfRawData:  # high-entropy "compressed" body
            start, size = sec.PointerToRawData, sec.SizeOfRawData
            data[start:start + size] = bytes(rnd.getrandbits(8) for _ in range(size))
    first = pe.sections[0]
    first.Characteristics = SCN_EXEC | SCN_READ | SCN_WRITE | SCN_CODE
    first.SizeOfRawData = 0
    if first.Misc_VirtualSize < 0x10000:
        first.Misc_VirtualSize = 0x10000
    pe.sections[1].Characteristics |= SCN_EXEC | SCN_WRITE
    # copy the edited headers onto the edited body
    hdr = pe.write()
    data[:pe.OPTIONAL_HEADER.SizeOfHeaders] = hdr[:pe.OPTIONAL_HEADER.SizeOfHeaders]
    pe.close()
    return bytes(data)


def make(src: str, dst: str, seed: int = 7) -> None:
    with open(src, "rb") as fh:
        out = make_bytes(fh.read(), seed)
    with open(dst, "wb") as fh:
        fh.write(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    make(sys.argv[1], sys.argv[2])
    print("wrote", os.path.abspath(sys.argv[2]))
