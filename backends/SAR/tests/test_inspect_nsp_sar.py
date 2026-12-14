import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1] / "native-harmonyos" / "sar" / "inspect_nsp_sar.py"
SPEC = importlib.util.spec_from_file_location("inspect_nsp_sar", SCRIPT)
sar = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sar)


def record(name, title=sar.BASE_TITLE, content_type=0):
    return dict(name=name, nca_offset=0, size=0x1000,
                content_type=content_type, title_id=title)


def header(bktr=False):
    data = bytearray(0xC00)
    if bktr:
        data[0x404] = 4
    return bytes(data)


class ProgramSelectorTests(unittest.TestCase):
    def setUp(self):
        self.program = (record("program.nca"), header())
        self.meta = (record("meta.cnmt.nca", content_type=1), header())
        self.control = (record("control.nca", content_type=2), header())

    def test_accepts_single_base_nsp(self):
        selected, _ = sar.select_base_program([self.meta, self.program, self.control])
        self.assertIs(selected, self.program[0])

    def test_patches_exefs_and_romfs_bindings(self):
        exefs = SimpleNamespace(program_nca=object())
        romfs = SimpleNamespace(program_nca=object())
        sar.install_program_selector(exefs, romfs)
        self.assertIs(exefs.program_nca, sar.select_base_program)
        self.assertIs(romfs.program_nca, sar.select_base_program)

    def test_rejects_dlc_or_mixed_title(self):
        dlc = (record("dlc.nca", title="0100CE001643C000"), header())
        with self.assertRaisesRegex(ValueError, "Mixed-title"):
            sar.select_base_program([self.meta, self.program, dlc])

    def test_rejects_update_title_in_metadata(self):
        update_meta = (record("update.cnmt.nca", title="01008D7016438800",
                              content_type=1), header())
        with self.assertRaisesRegex(ValueError, "Mixed-title"):
            sar.select_base_program([update_meta, self.program, self.control])

    def test_rejects_bktr_program(self):
        update = (record("update.nca"), header(bktr=True))
        with self.assertRaisesRegex(ValueError, "BKTR"):
            sar.select_base_program([self.meta, update, self.control])

    def test_rejects_multiple_programs(self):
        other = (record("other.nca"), header())
        with self.assertRaisesRegex(ValueError, "exactly one base Program"):
            sar.select_base_program([self.meta, self.program, other])

    def test_rejects_missing_or_multiple_meta(self):
        with self.assertRaisesRegex(ValueError, "exactly one base Meta"):
            sar.select_base_program([self.program, self.control])
        with self.assertRaisesRegex(ValueError, "exactly one base Meta"):
            sar.select_base_program([self.meta, self.meta, self.program])

    def test_rejects_update_mode(self):
        with self.assertRaisesRegex(ValueError, "base NSP only"):
            sar.select_base_program([self.meta, self.program], update=True)


class ModuleFactTests(unittest.TestCase):
    def test_reads_build_id_and_memory_image_layout(self):
        raw = bytearray(0x70)
        raw[:4] = b"NSO0"
        struct.pack_into("<I", raw, 0x0C, 0x3F)
        struct.pack_into("<III", raw, 0x10, 0x70, 0, 0x1000)
        struct.pack_into("<III", raw, 0x20, 0x70, 0x1000, 0x2000)
        struct.pack_into("<III", raw, 0x30, 0x70, 0x3000, 0x100)
        struct.pack_into("<I", raw, 0x3C, 0x200)
        raw[0x40:0x50] = bytes(range(16))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "main"
            path.write_bytes(raw)
            build_id, image = sar.module_facts(path)
        self.assertEqual(build_id, bytes(range(16)).hex())
        self.assertEqual(image, dict(text=0x1000, rodata=0x2000, data=0x100,
                                     bss=0x200, size=0x3300))


if __name__ == "__main__":
    unittest.main()
