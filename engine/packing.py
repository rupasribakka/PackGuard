"""Stage 2 - packing-aware static analysis (rule based, no execution).

Six rules add weight to a packing score (0-100). Score >= 50 means "packed".
Every fired rule is returned as a human-readable reason.
"""
from __future__ import annotations

PACKED_THRESHOLD = 50
HIGH_ENTROPY = 7.2

KNOWN_PACKER_SECTIONS = {
    "upx0": "UPX", "upx1": "UPX", "upx2": "UPX", "upx!": "UPX",
    ".aspack": "ASPack", ".adata": "ASPack",
    ".mpress1": "MPRESS", ".mpress2": "MPRESS",
    ".themida": "Themida", ".winlice": "WinLicense",
    ".vmp0": "VMProtect", ".vmp1": "VMProtect", ".vmp2": "VMProtect",
    ".petite": "Petite", ".nsp0": "NsPack", ".nsp1": "NsPack", ".nsp2": "NsPack",
    "pec1": "PECompact", "pec2": "PECompact", "pecompact2": "PECompact",
    ".enigma1": "Enigma", ".enigma2": "Enigma", ".packed": "Generic packer",
    ".perplex": "Perplex", ".yp": "Y0da", "fsg!": "FSG", "mew": "MEW",
}

LOADER_ONLY_APIS = {
    "loadlibrarya", "loadlibraryw", "loadlibraryexa", "loadlibraryexw",
    "getprocaddress", "virtualprotect", "virtualalloc", "exitprocess",
}

RULES = {
    "R1": ("High-entropy section", 30),
    "R2": ("Known packer section name", 30),
    "R3": ("Writable and executable section", 15),
    "R4": ("Tiny or loader-only import table", 15),
    "R5": ("Unusual entry-point location", 10),
    "R6": ("Executable section with no raw data", 10),
}


def analyse_packing(parsed: dict) -> dict:
    sections = parsed["sections"]
    header = parsed["header"]
    reasons: list[dict] = []
    packer_hint = ""

    def fire(code: str, detail: str):
        label, weight = RULES[code]
        reasons.append({"code": code, "label": label, "detail": detail, "weight": weight})

    # R1 - high entropy (ignore tiny sections, entropy is meaningless there)
    hot = [s for s in sections if s["raw_size"] >= 512 and s["entropy"] > HIGH_ENTROPY]
    if hot:
        top = max(hot, key=lambda s: s["entropy"])
        fire("R1", f"{len(hot)} section(s) above {HIGH_ENTROPY}; highest is {top['name'] or '(unnamed)'} at {top['entropy']:.2f}")

    # R2 - packer section names
    for s in sections:
        hint = KNOWN_PACKER_SECTIONS.get(s["name"].lower())
        if hint:
            packer_hint = hint
            fire("R2", f"Section '{s['name']}' is typical of {hint}")
            break

    # R3 - W+X
    wx = [s["name"] or "(unnamed)" for s in sections if s["is_exec"] and s["is_write"]]
    if wx:
        fire("R3", "Writable and executable: " + ", ".join(wx[:4]))

    # R4 - imports (skipped for .NET, which always imports only mscoree!_CorExeMain)
    if not header["is_dotnet"]:
        funcs = [f.lower() for fs in parsed["imports"].values() for f in fs]
        total = len(funcs) + parsed["import_ordinals"]
        if total < 10:
            fire("R4", f"Only {total} imported function(s)")
        elif funcs and set(funcs) <= LOADER_ONLY_APIS:
            fire("R4", "Imports only loader functions (LoadLibrary / GetProcAddress)")

    # R5 - entry point location
    ep_idx = parsed["entry_section_index"]
    first_exec = parsed["first_exec_section_index"]
    if ep_idx == -1:
        fire("R5", "Entry point lies outside every section")
    elif len(sections) > 1 and ep_idx == len(sections) - 1:
        fire("R5", f"Entry point is in the last section ({sections[ep_idx]['name']})")
    elif first_exec != -1 and ep_idx != first_exec:
        fire("R5", f"Entry point is in {sections[ep_idx]['name']}, not the first code section")

    # R6 - executable section reserved in memory but empty on disk (unpacking stub target)
    empty_exec = [s["name"] or "(unnamed)" for s in sections if s["is_exec"] and s["raw_size"] == 0 and s["virtual_size"] > 0]
    if empty_exec:
        fire("R6", "Empty on disk but executable in memory: " + ", ".join(empty_exec[:4]))

    score = min(100, sum(r["weight"] for r in reasons))
    return {
        "score": score,
        "is_packed": score >= PACKED_THRESHOLD,
        "reasons": reasons,
        "rules_fired": len(reasons),
        "packer_hint": packer_hint,
        "known_packer": bool(packer_hint),
        "max_entropy": max((s["entropy"] for s in sections), default=0.0),
    }
