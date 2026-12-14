#!/usr/bin/env python3
"""Inspect and extract the Asian 13 Sentinels: Aegis Rim 1.00 base NSP.

The package is accepted only when every NCA belongs to 01008D7016438000, exactly
one Meta NCA and one non-BKTR Program NCA are present, and the container is NSP.
ExeFS and RomFS both use that selector: extract_romfs.py imported the reference
program_nca function, so replacing only extract_exefs.program_nca is not enough.

Local outputs contain game material and stay below --out. --record-expected writes
only names, sizes, hashes and layout facts to assets/expected-sar-v0.json after the
actual modules match the published Asian profile's build IDs. No key values are
printed or included in a report.

Usage:
  python -B inspect_nsp_sar.py <base.nsp> --keys <prod.keys> --out <prepared/sar>
      [--reference <totk-android>] [--exefs-only] [--record-expected]
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REFERENCE = Path(__file__).resolve().parents[3] / "totk-android"
EXPECTED = ROOT / "assets" / "expected-sar-v0.json"
BASE_TITLE = "01008D7016438000"
VERSION = "v0"
MODULES = ("main", "subsdk0", "sdk")
ROMFS_MARKER = "ROBO_CN.CPK"
PROFILE_PIN = "028a26319eae744d9c1ad90406624ae384a4c857"
PUBLISHED_BUILD_ID = {
    "main": "311947020f64f5742ce3c16162c4d87f",
    "subsdk0": "507f19d1240d09d00992248e8a0fd77e",
    "sdk": "2d369d9999e3e10e665106f840ffff9b",
}
CONTENT_KIND = {
    0: "program",
    1: "meta",
    2: "control",
    3: "manual",
    4: "data",
    5: "public_data",
}
LANGUAGES = (
    "AmericanEnglish", "BritishEnglish", "Japanese", "French", "German",
    "LatinAmericanSpanish", "Spanish", "Italian", "Dutch", "CanadianFrench",
    "Portuguese", "Russian", "Korean", "TraditionalChinese",
    "SimplifiedChinese", "BrazilianPortuguese",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def has_bktr(header):
    return any(header[0x400 + index * 512 + 4] == 4 for index in range(4))


def select_base_program(records, update=False):
    """Return the only valid base Program NCA, rejecting updates, DLC and mixes."""
    require(not update, "13 Sentinels v0 accepts the base NSP only, not an update")
    require(records, "The package has no NCAs")
    wrong = sorted({record["title_id"] for record, _ in records
                    if record["title_id"] != BASE_TITLE})
    require(not wrong, "Mixed-title, update or DLC package; expected only " + BASE_TITLE)
    metadata = [(record, header) for record, header in records
                if record["content_type"] == 1]
    require(len(metadata) == 1, "Expected exactly one base Meta NCA")
    programs = [(record, header) for record, header in records
                if record["content_type"] == 0]
    require(len(programs) == 1, "Expected exactly one base Program NCA")
    record, header = programs[0]
    require(record["title_id"] == BASE_TITLE, "Program NCA belongs to another title")
    require(not has_bktr(header), "BKTR update Program NCA is not the v0 base game")
    return record, header


def install_program_selector(exefs_module, romfs_module=None):
    """Patch both imported references; extract_romfs.py has its own binding."""
    exefs_module.program_nca = select_base_program
    if romfs_module is not None:
        romfs_module.program_nca = select_base_program


def call_main(module, argv):
    old_argv = sys.argv
    try:
        sys.argv = argv
        module.main()
    finally:
        sys.argv = old_argv


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sdk_addon(header):
    value = struct.unpack_from("<I", header, 0x21C)[0]
    return "%d.%d.%d.%d" % (value >> 24, (value >> 16) & 0xFF,
                            (value >> 8) & 0xFF, value & 0xFF)


def inventory(records):
    return [dict(name=record["name"], size=record["size"],
                 content_type=record["content_type"],
                 content_kind=CONTENT_KIND.get(record["content_type"],
                                               str(record["content_type"])),
                 title_id=record["title_id"],
                 key_generation=max(header[0x206], header[0x220]),
                 sdk_addon=sdk_addon(header),
                 rights_managed=header[0x230:0x240] != bytes(16),
                 bktr=has_bktr(header)) for record, header in records]


def nacp_text(data, offset, size):
    return data[offset:offset + size].split(b"\0", 1)[0].decode("utf-8", "replace")


def control_facts(data, control):
    require(len(data) >= 0x3098, "Truncated control.nacp")
    titles = {LANGUAGES[index]: nacp_text(data, index * 0x300, 0x200)
              for index in range(16) if nacp_text(data, index * 0x300, 0x200)}
    return dict(
        control_nca=control["name"], control_title_id=control["title_id"],
        nacp_sha256=hashlib.sha256(data).hexdigest(), titles=titles,
        publisher=nacp_text(data, 0x200, 0x100),
        display_version=nacp_text(data, 0x3060, 0x10),
        supported_language_flag="0x%08x" % struct.unpack_from("<I", data, 0x302C)[0],
        startup_user_account=data[0x3025],
        user_save_size=struct.unpack_from("<Q", data, 0x3080)[0],
        user_journal_size=struct.unpack_from("<Q", data, 0x3088)[0],
        device_save_size=struct.unpack_from("<Q", data, 0x3090)[0],
    )


def module_facts(path):
    raw = path.read_bytes()
    require(raw[:4] == b"NSO0" and len(raw) >= 0x70, path.name + ": not an NSO0 module")
    flags = struct.unpack_from("<I", raw, 0x0C)[0]
    require(flags == 0x3F, "%s: expected three LZ4 segments, flags %#x" % (path.name, flags))
    u32 = lambda offset: struct.unpack_from("<I", raw, offset)[0]
    segments = [(u32(0x10 + 16 * index + 4), u32(0x10 + 16 * index + 8))
                for index in range(3)]
    bss = u32(0x3C)
    return raw[0x40:0x50].hex(), dict(
        text=segments[0][1], rodata=segments[1][1], data=segments[2][1], bss=bss,
        size=segments[2][0] + segments[2][1] + bss,
    )


def npdm_facts(path):
    data = path.read_bytes()
    require(data[:4] == b"META", "Invalid main.npdm")
    flags = data[0x0C]
    aci_offset, aci_size = struct.unpack_from("<II", data, 0x70)
    aci = data[aci_offset:aci_offset + aci_size]
    require(aci[:4] == b"ACI0", "Invalid NPDM ACI0")
    program_id = struct.unpack_from("<Q", aci, 0x10)[0]
    return dict(
        name=data[0x20:0x30].split(b"\0", 1)[0].decode("ascii", "replace"),
        flags="0x%02x" % flags,
        address_space={0: "32-bit", 1: "64-bit old (36-bit)",
                       2: "32-bit without reserved", 3: "39-bit"}.get((flags >> 1) & 7, "?"),
        system_resource_size=struct.unpack_from("<I", data, 0x14)[0],
        main_thread_priority=data[0x0E], main_thread_core=data[0x0F],
        main_thread_stack_size=struct.unpack_from("<I", data, 0x1C)[0],
        program_id="%016X" % program_id,
    )


def make_identity(out, control, exefs_manifest, include_romfs):
    exefs = out / "exefs"
    expected_files = {"main", "main.npdm", "rtld", "subsdk0", "sdk"}
    actual_files = {path.name for path in exefs.iterdir() if path.is_file()}
    require(actual_files == expected_files,
            "Unexpected ExeFS file set: " + ", ".join(sorted(actual_files)))
    builds, images = {}, {}
    for name in MODULES + ("rtld",):
        builds[name], image = module_facts(exefs / name)
        if name in MODULES:
            images[name] = image
            require(builds[name] == PUBLISHED_BUILD_ID[name],
                    "%s Build ID differs from the published Asian v0 profile" % name)
    npdm = npdm_facts(exefs / "main.npdm")
    require(npdm["program_id"] == BASE_TITLE, "NPDM program ID is another title")
    require(npdm["system_resource_size"] == 0, "Unexpected system resource size")
    hashes = {entry["name"]: entry["sha256"] for entry in exefs_manifest["files"]}
    require(set(hashes) == expected_files, "ExeFS manifest file set differs from ExeFS")
    identity = dict(
        title=BASE_TITLE, name="13 Sentinels: Aegis Rim", version=VERSION,
        display_version=control["display_version"], sdk="11.4.3",
        note=("Recorded from the player's base NSP after strict title/Meta/Program selection and "
              "full ExeFS and RomFS hash verification. Build IDs cross-check seedds/nxnative's "
              "Asian profile at " + PROFILE_PIN + ". The memory layout below is published profile "
              "data for this module set, not a measurement from a HarmonyOS device."),
        program_nca={"base": exefs_manifest["program"]["name"]},
        modules=list(MODULES), build_id=builds, exefs_sha256=hashes, npdm=npdm,
        memory=dict(mem_reserve="0x100000000", mem_alias="0x10000000",
                    mem_stack="0x10000000", app_pool="0xCD500000",
                    system_resource_size=0, alloc_big_align=True),
        depth_mode="zero", image=images, rewritten_sha256={},
    )
    if include_romfs:
        report = json.loads((out / "romfs" / "index.json").read_text(encoding="utf-8"))
        require(report.get("status") == "pass", "RomFS verification did not pass")
        require((out / "romfs" / "romfs.bin").stat().st_size == report.get("romfs_size"),
                "RomFS image size differs from its index")
        files = report.get("files") or []
        require(any(Path(entry.get("path", "")).name == ROMFS_MARKER for entry in files),
                "RomFS marker " + ROMFS_MARKER + " is missing")
        identity["romfs"] = dict(romfs_size=report["romfs_size"],
                                 romfs_sha256=report["romfs_sha256"], files=len(files))
    return identity


def check_or_record_expected(identity, record):
    if not EXPECTED.is_file():
        require(record, "No expected identity file; use --record-expected for this verified first import")
        EXPECTED.parent.mkdir(parents=True, exist_ok=True)
        write_json(EXPECTED, identity)
        return "recorded"
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    for key in ("title", "name", "version", "display_version", "sdk", "modules",
                "build_id", "exefs_sha256", "npdm", "depth_mode", "image", "romfs"):
        if key in expected or key in identity:
            require(expected.get(key) == identity.get(key),
                    "Extracted identity differs from %s: %s" % (EXPECTED.name, key))
    require(not record or expected == identity,
            "Refusing to replace an existing expected identity file")
    return "matched"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("game", type=Path)
    parser.add_argument("--keys", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--exefs-only", action="store_true")
    parser.add_argument("--record-expected", action="store_true")
    args = parser.parse_args()
    require(args.game.is_file(), "Game NSP does not exist")
    require(args.keys.is_file(), "prod.keys does not exist")
    require(not args.out.exists(), "Output already exists; choose a new directory")
    require(not (args.exefs_only and args.record_expected),
            "A complete expected identity requires verified RomFS; omit --exefs-only")
    scripts = args.reference / "games" / "totk" / "scripts"
    require((scripts / "extract_exefs.py").is_file() and
            (scripts / "extract_romfs.py").is_file() and
            (scripts / "extract_shared_fonts.py").is_file(),
            "The totk-android extraction scripts are missing")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    import extract_exefs as ex
    import extract_romfs as romfs
    from extract_shared_fonts import Slice, nca_romfs

    install_program_selector(ex, romfs)
    with args.game.open("rb") as source:
        kind, entries = ex.container_entries(source, args.game.stat().st_size)
        require(kind == "nsp", "Expected an uncompressed base NSP (PFS0), not XCI")
        keys = ex.load_keys(args.keys)
        tickets = ex.common_tickets(source, entries)
        records = ex.nca_inventory(source, entries, keys)
        program, _ = select_base_program(records)
        controls = [(record, header) for record, header in records
                    if record["content_type"] == 2]
        require(len(controls) == 1, "Expected exactly one base Control NCA")
        control = controls[0][0]

    args.out.mkdir(parents=True)
    write_json(args.out / "nsp-inventory.json",
               dict(container=kind, source_size=args.game.stat().st_size,
                    ncas=inventory(records)))
    call_main(ex, ["extract_exefs.py", str(args.game), "--keys", str(args.keys),
                   "--output", str(args.out / "exefs")])

    control_dir = args.out / "control"
    control_dir.mkdir()
    temporary = args.out / "control.romfs.tmp"
    nca_romfs(Slice(args.game, control["nca_offset"]), keys, temporary, tickets)
    try:
        entries_in_control = romfs.index_romfs(temporary)
        with temporary.open("rb") as image:
            for entry in entries_in_control:
                relative = entry["path"]
                require(Path(relative).name == relative,
                        "Nested control RomFS paths are not accepted")
                data = ex.read_at(image, entry["offset"], entry["size"])
                (control_dir / relative).write_bytes(data)
    finally:
        temporary.unlink(missing_ok=True)
    control_data = control_facts((control_dir / "control.nacp").read_bytes(), control)
    control_data["files"] = sorted(path.name for path in control_dir.iterdir())
    write_json(args.out / "control.json", control_data)

    if not args.exefs_only:
        call_main(romfs, ["extract_romfs.py", "--keys", str(args.keys),
                          "--manifest", str(args.out / "extraction-manifest.json"),
                          "--output", str(args.out / "romfs")])
    exefs_manifest = json.loads((args.out / "extraction-manifest.json").read_text(encoding="utf-8"))
    identity = make_identity(args.out, control_data, exefs_manifest, not args.exefs_only)
    write_json(args.out / "identity.json", identity)
    expected_state = None
    if not args.exefs_only:
        expected_state = check_or_record_expected(identity, args.record_expected)
    print(json.dumps(dict(status="pass", title=BASE_TITLE,
                          display_version=control_data["display_version"],
                          program=program["name"], modules=list(MODULES),
                          exefs_files=len(identity["exefs_sha256"]),
                          romfs_files=(identity.get("romfs") or {}).get("files"),
                          expected=expected_state), indent=2), flush=True)


if __name__ == "__main__":
    main()
