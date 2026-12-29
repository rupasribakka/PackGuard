"""Stage 4 - additional static features (48 numbers per file).

The order of FEATURE_NAMES is fixed: trained scalers and SVMs depend on it.
Groups: sections (16), entry point and runtime (6), imports (14), header (9), packing (3).
"""
from __future__ import annotations

import numpy as np

from .packing import HIGH_ENTROPY
from .pe_parser import STANDARD_SECTION_NAMES

FEATURE_NAMES = [
    # sections (16)
    "sec_count", "sec_entropy_mean", "sec_entropy_max", "sec_entropy_min", "sec_entropy_std",
    "sec_high_entropy_count", "sec_exec_count", "sec_write_count", "sec_wx_count",
    "sec_raw_virtual_ratio_mean", "sec_raw_virtual_ratio_max",
    "size_of_code_log", "size_of_init_data_log", "size_of_image_log",
    "sec_nonstandard_names", "ep_section_entropy",
    # entry point and runtime (6)
    "ep_section_index", "ep_in_last_section", "ep_relative_offset", "ep_section_exec",
    "ep_rva_ratio", "is_dotnet",
    # imports (14)
    "imp_dll_count", "imp_func_count", "imp_ordinal_count",
    "imp_kernel32", "imp_advapi32", "imp_ws2_32", "imp_wininet", "imp_crypt32", "imp_ntdll",
    "api_injection", "api_registry", "api_network", "api_crypto", "api_antidebug",
    # header (9)
    "hdr_timestamp_valid", "hdr_checksum_bad", "hdr_subsystem", "hdr_aslr", "hdr_dep",
    "hdr_linker_major", "hdr_data_dirs_used", "hdr_has_resources", "hdr_has_tls",
    # packing (3)
    "pack_score", "pack_rules_fired", "pack_known_packer",
]
assert len(FEATURE_NAMES) == 48

# Readable labels for the explanation tab
FEATURE_LABELS = {
    "sec_count": "Number of sections", "sec_entropy_mean": "Mean section entropy",
    "sec_entropy_max": "Highest section entropy", "sec_entropy_min": "Lowest section entropy",
    "sec_entropy_std": "Spread of section entropy", "sec_high_entropy_count": "High-entropy sections",
    "sec_exec_count": "Executable sections", "sec_write_count": "Writable sections",
    "sec_wx_count": "Writable + executable sections", "sec_raw_virtual_ratio_mean": "Disk/memory size ratio (mean)",
    "sec_raw_virtual_ratio_max": "Disk/memory size ratio (max)", "size_of_code_log": "Size of code",
    "size_of_init_data_log": "Size of initialised data", "size_of_image_log": "Size of image",
    "sec_nonstandard_names": "Non-standard section names", "ep_section_entropy": "Entry-point section entropy",
    "ep_section_index": "Entry-point section index", "ep_in_last_section": "Entry point in last section",
    "ep_relative_offset": "Entry-point offset in its section", "ep_section_exec": "Entry-point section executable",
    "ep_rva_ratio": "Entry point / image size", "is_dotnet": ".NET assembly",
    "imp_dll_count": "Imported DLLs", "imp_func_count": "Imported functions", "imp_ordinal_count": "Imports by ordinal",
    "imp_kernel32": "Imports kernel32", "imp_advapi32": "Imports advapi32", "imp_ws2_32": "Imports ws2_32 (sockets)",
    "imp_wininet": "Imports wininet (HTTP)", "imp_crypt32": "Imports crypt32", "imp_ntdll": "Imports ntdll",
    "api_injection": "Process-injection APIs", "api_registry": "Registry APIs", "api_network": "Network APIs",
    "api_crypto": "Crypto APIs", "api_antidebug": "Anti-debug APIs",
    "hdr_timestamp_valid": "Valid compile timestamp", "hdr_checksum_bad": "Missing or wrong checksum",
    "hdr_subsystem": "Subsystem", "hdr_aslr": "ASLR enabled", "hdr_dep": "DEP enabled",
    "hdr_linker_major": "Linker version", "hdr_data_dirs_used": "Data directories used",
    "hdr_has_resources": "Has resources", "hdr_has_tls": "Has TLS callbacks",
    "pack_score": "Packing score", "pack_rules_fired": "Packing rules fired", "pack_known_packer": "Known packer",
}

API_GROUPS = {
    "api_injection": ("virtualallocex", "writeprocessmemory", "createremotethread", "ntunmapviewofsection",
                      "zwunmapviewofsection", "setthreadcontext", "queueuserapc", "openprocess", "resumethread"),
    "api_registry": ("regopenkey", "regsetvalue", "regcreatekey", "regdeletekey", "regqueryvalue"),
    "api_network": ("internetopen", "internetconnect", "httpsendrequest", "httpopenrequest", "urldownloadtofile",
                    "wsastartup", "socket", "connect", "send", "recv", "winhttpopen", "gethostbyname"),
    "api_crypto": ("cryptencrypt", "cryptdecrypt", "cryptacquirecontext", "cryptgenkey", "cryptimportkey",
                   "bcryptencrypt", "bcryptdecrypt", "crypthashdata"),
    "api_antidebug": ("isdebuggerpresent", "checkremotedebuggerpresent", "ntqueryinformationprocess",
                      "outputdebugstring", "gettickcount", "queryperformancecounter"),
}

GROUP_TITLES = {
    "api_injection": "Process injection", "api_registry": "Registry", "api_network": "Network",
    "api_crypto": "Cryptography", "api_antidebug": "Anti-debugging",
}


def _base(name: str) -> str:
    n = name.lower()
    return n[:-1] if n.endswith(("a", "w")) and len(n) > 4 and n[-2].isalpha() else n


def suspicious_api_hits(imports: dict) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {k: [] for k in API_GROUPS}
    for funcs in imports.values():
        for f in funcs:
            low, base = f.lower(), _base(f)
            for group, prefixes in API_GROUPS.items():
                if any(low == p or base == p or (len(p) > 6 and low.startswith(p)) for p in prefixes):
                    hits[group].append(f)
    return hits


def _log(x: float) -> float:
    return float(np.log1p(max(x, 0)))


def extract_static_features(parsed: dict, packing: dict) -> np.ndarray:
    secs, hdr, imports = parsed["sections"], parsed["header"], parsed["imports"]
    ent = np.array([s["entropy"] for s in secs] or [0.0])
    ratios = np.array([(s["raw_size"] / s["virtual_size"]) if s["virtual_size"] else 1.0 for s in secs] or [1.0])
    ratios = np.clip(ratios, 0, 10)
    ep_idx = parsed["entry_section_index"]
    ep_sec = secs[ep_idx] if ep_idx >= 0 else None
    ep_span = max(ep_sec["virtual_size"], ep_sec["raw_size"], 1) if ep_sec else 1
    dlls = set(imports)
    hits = suspicious_api_hits(imports)

    v = {
        "sec_count": len(secs),
        "sec_entropy_mean": float(ent.mean()), "sec_entropy_max": float(ent.max()),
        "sec_entropy_min": float(ent.min()), "sec_entropy_std": float(ent.std()),
        "sec_high_entropy_count": sum(1 for s in secs if s["raw_size"] >= 512 and s["entropy"] > HIGH_ENTROPY),
        "sec_exec_count": sum(s["is_exec"] for s in secs), "sec_write_count": sum(s["is_write"] for s in secs),
        "sec_wx_count": sum(s["is_exec"] and s["is_write"] for s in secs),
        "sec_raw_virtual_ratio_mean": float(ratios.mean()), "sec_raw_virtual_ratio_max": float(ratios.max()),
        "size_of_code_log": _log(hdr["size_of_code"]), "size_of_init_data_log": _log(hdr["size_of_init_data"]),
        "size_of_image_log": _log(hdr["size_of_image"]),
        "sec_nonstandard_names": sum(1 for s in secs if s["name"].lower() not in STANDARD_SECTION_NAMES),
        "ep_section_entropy": ep_sec["entropy"] if ep_sec else 0.0,
        "ep_section_index": ep_idx,
        "ep_in_last_section": int(ep_idx >= 0 and len(secs) > 1 and ep_idx == len(secs) - 1),
        "ep_relative_offset": ((hdr["entry_point"] - ep_sec["virtual_address"]) / ep_span) if ep_sec else -1.0,
        "ep_section_exec": int(bool(ep_sec and ep_sec["is_exec"])),
        "ep_rva_ratio": hdr["entry_point"] / hdr["size_of_image"] if hdr["size_of_image"] else 0.0,
        "is_dotnet": int(hdr["is_dotnet"]),
        "imp_dll_count": len(dlls), "imp_func_count": sum(len(f) for f in imports.values()),
        "imp_ordinal_count": parsed["import_ordinals"],
        "imp_kernel32": int("kernel32.dll" in dlls), "imp_advapi32": int("advapi32.dll" in dlls),
        "imp_ws2_32": int("ws2_32.dll" in dlls or "wsock32.dll" in dlls), "imp_wininet": int("wininet.dll" in dlls),
        "imp_crypt32": int("crypt32.dll" in dlls), "imp_ntdll": int("ntdll.dll" in dlls),
        **{g: len(set(h)) for g, h in hits.items()},
        "hdr_timestamp_valid": int(hdr["timestamp_valid"]), "hdr_checksum_bad": int(hdr["checksum_bad"]),
        "hdr_subsystem": hdr["subsystem"], "hdr_aslr": int(hdr["aslr"]), "hdr_dep": int(hdr["dep"]),
        "hdr_linker_major": hdr["linker_major"], "hdr_data_dirs_used": hdr["data_dirs_used"],
        "hdr_has_resources": int(hdr["has_resources"]), "hdr_has_tls": int(hdr["has_tls"]),
        "pack_score": packing["score"], "pack_rules_fired": packing["rules_fired"],
        "pack_known_packer": int(packing["known_packer"]),
    }
    return np.array([float(v[name]) for name in FEATURE_NAMES], dtype=np.float32)


def imports_summary(parsed: dict) -> dict:
    hits = suspicious_api_hits(parsed["imports"])
    return {
        "dll_count": len(parsed["imports"]),
        "function_count": sum(len(f) for f in parsed["imports"].values()),
        "ordinal_count": parsed["import_ordinals"],
        "dlls": [{"name": d, "count": len(f), "functions": sorted(f)[:60]} for d, f in sorted(parsed["imports"].items())],
        "suspicious": [{"group": GROUP_TITLES[g], "apis": sorted(set(h))} for g, h in hits.items() if h],
    }
