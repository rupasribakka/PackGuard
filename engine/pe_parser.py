"""Stage 1 - static PE parsing.

Reads a Windows PE file WITHOUT executing it and returns:
  * the PE metadata byte sequence used by MCPDS (PE header + section table)
  * per-section information (sizes, entropy, permissions)
  * imports, header fields and simple flags used by later stages
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from datetime import datetime, timezone

import pefile

SCN_MEM_EXECUTE = 0x20000000
SCN_MEM_WRITE = 0x80000000
SCN_CNT_CODE = 0x00000020

STANDARD_SECTION_NAMES = {
    ".text", ".data", ".rdata", ".rsrc", ".reloc", ".idata", ".edata", ".pdata",
    ".bss", ".tls", ".crt", ".didat", ".gfids", ".00cfg", ".xdata", "code", "data",
    ".itext", ".sdata", ".textbss", ".orpc", "bss", ".debug", ".rodata", ".ndata",
}


MACHINE_NAMES = {0x14C: "x86 (32-bit)", 0x8664: "x64 (AMD64)", 0xAA64: "ARM64", 0x1C0: "ARM", 0x1C4: "ARM Thumb-2", 0x200: "Itanium"}


class InvalidPEError(ValueError):
    """Raised when the uploaded file is not a parseable Windows PE file."""


def shannon_entropy(data: bytes) -> float:
    """Shannon entropy in bits per byte (0.0 - 8.0)."""
    if not data:
        return 0.0
    n = len(data)
    return -sum((c / n) * math.log2(c / n) for c in Counter(data).values())


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _section_name(sec) -> str:
    return sec.Name.rstrip(b"\x00").decode("latin-1", errors="replace").strip()


def parse_pe(path: str | None = None, data: bytes | None = None) -> dict:
    """Parse a PE file from a path or raw bytes. Never executes anything."""
    if data is None:
        with open(path, "rb") as fh:
            data = fh.read()
    if len(data) < 64 or data[:2] != b"MZ":
        raise InvalidPEError("Not a Windows executable (missing MZ signature).")
    try:
        pe = pefile.PE(data=data, fast_load=True)
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_TLS"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"],
        ])
    except pefile.PEFormatError as exc:
        raise InvalidPEError(f"Not a valid PE file: {exc}") from exc

    try:
        return _extract(pe, data)
    finally:
        pe.close()


def _extract(pe: pefile.PE, data: bytes) -> dict:
    fh, oh = pe.FILE_HEADER, pe.OPTIONAL_HEADER

    # ---- PE metadata bytes (MCPDS): PE signature + COFF + optional header + section table
    e_lfanew = pe.DOS_HEADER.e_lfanew
    header_len = 4 + 20 + fh.SizeOfOptionalHeader
    table_len = 40 * fh.NumberOfSections
    metadata = data[e_lfanew:e_lfanew + header_len + table_len]

    # ---- sections
    ep = oh.AddressOfEntryPoint
    sections, first_exec_idx, ep_idx = [], None, -1
    for i, sec in enumerate(pe.sections):
        raw = sec.get_data() if sec.SizeOfRawData else b""
        ch = sec.Characteristics
        is_exec = bool(ch & SCN_MEM_EXECUTE) or bool(ch & SCN_CNT_CODE)
        is_write = bool(ch & SCN_MEM_WRITE)
        vsize = sec.Misc_VirtualSize or sec.SizeOfRawData
        contains_ep = sec.VirtualAddress <= ep < sec.VirtualAddress + max(vsize, sec.SizeOfRawData)
        if contains_ep and ep_idx == -1:
            ep_idx = i
        if is_exec and first_exec_idx is None:
            first_exec_idx = i
        sections.append({
            "index": i,
            "name": _section_name(sec),
            "virtual_address": sec.VirtualAddress,
            "virtual_size": sec.Misc_VirtualSize,
            "raw_size": sec.SizeOfRawData,
            "raw_offset": sec.PointerToRawData,
            "entropy": round(shannon_entropy(raw), 4),
            "characteristics": ch,
            "is_exec": is_exec,
            "is_write": is_write,
            "is_entry": False,
        })
    if ep_idx >= 0:
        sections[ep_idx]["is_entry"] = True

    # ---- imports
    imports: dict[str, list[str]] = {}
    n_ordinal = 0
    for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []) or []:
        dll = entry.dll.decode("latin-1", errors="replace").lower()
        funcs = imports.setdefault(dll, [])
        for imp in entry.imports:
            if imp.name:
                funcs.append(imp.name.decode("latin-1", errors="replace"))
            else:
                n_ordinal += 1

    # ---- header facts
    ts = fh.TimeDateStamp
    ts_valid = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp() <= ts <= datetime.now(timezone.utc).timestamp() + 86400
    try:
        computed_checksum = pe.generate_checksum()
    except Exception:  # very malformed files
        computed_checksum = -1
    dirs = oh.DATA_DIRECTORY
    com_dir = dirs[14] if len(dirs) > 14 else None
    is_dotnet = bool(com_dir and com_dir.VirtualAddress and com_dir.Size)

    header = {
        "machine": MACHINE_NAMES.get(fh.Machine, hex(fh.Machine)),
        "is_dll": bool(fh.Characteristics & 0x2000),
        "timestamp": ts,
        "timestamp_valid": ts_valid,
        "timestamp_utc": datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M") if ts_valid else "invalid",
        "subsystem": oh.Subsystem,
        "entry_point": ep,
        "entry_point_hex": hex(ep),
        "image_base": hex(oh.ImageBase),
        "size_of_image": oh.SizeOfImage,
        "size_of_code": oh.SizeOfCode,
        "size_of_init_data": oh.SizeOfInitializedData,
        "checksum": oh.CheckSum,
        "checksum_bad": oh.CheckSum == 0 or oh.CheckSum != computed_checksum,
        "aslr": bool(oh.DllCharacteristics & 0x0040),
        "dep": bool(oh.DllCharacteristics & 0x0100),
        "linker_major": oh.MajorLinkerVersion,
        "data_dirs_used": sum(1 for d in dirs if d.VirtualAddress and d.Size),
        "has_resources": hasattr(pe, "DIRECTORY_ENTRY_RESOURCE"),
        "has_tls": hasattr(pe, "DIRECTORY_ENTRY_TLS"),
        "is_dotnet": is_dotnet,
        "number_of_sections": fh.NumberOfSections,
    }

    return {
        "sha256": sha256_of(data),
        "size_bytes": len(data),
        "metadata_bytes": metadata,
        "metadata_len": len(metadata),
        "sections": sections,
        "entry_section_index": ep_idx,
        "first_exec_section_index": first_exec_idx if first_exec_idx is not None else -1,
        "imports": imports,
        "import_ordinals": n_ordinal,
        "header": header,
    }
