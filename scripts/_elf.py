"""Read only the ELF64 headers of Android shared libraries, without extracting or loading them."""
import re
import struct
import zipfile
import zlib

PAGE = 16 * 1024
MACHINE = {"arm64-v8a": 183, "x86_64": 62}
HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
PROGRAM = struct.Struct("<II6Q")
PT_LOAD, PT_GNU_RELRO, PF_W = 1, 0x6474E552, 2


def headers(stream, size, abi):
    raw = stream.read(HEADER.size)
    if len(raw) != HEADER.size or raw[:4] != b"\x7fELF":
        return {"status": "UNKNOWN", "reason": "missing_elf_header"}
    ident, kind, machine, version, _, start, _, _, length, stride, count, *_ = HEADER.unpack(raw)
    if ident[4] == 1:
        return {"status": "MISMATCH", "reason": "elf32_in_64_bit_directory"}
    if ident[4:7] != b"\x02\x01\x01" or kind != 3 or version != 1 or length != HEADER.size:
        return {"status": "UNKNOWN", "reason": "unsupported_elf_format"}
    if machine != MACHINE[abi]:
        return {"status": "MISMATCH", "reason": "abi_machine_mismatch"}
    # Leave extended counts and unusually distant tables to the NDK tools.
    if (stride != PROGRAM.size or not 1 <= count <= 512 or start < length
            or start + count * stride > min(size, 1024 * 1024)):
        return {"status": "UNKNOWN", "reason": "unsupported_program_table"}
    stream.read(start - length)
    table = stream.read(count * stride)
    if len(table) != count * stride:
        return {"status": "UNKNOWN", "reason": "truncated_program_table"}

    loads, relro = [], []
    for tag, flags, offset, addr, _, filesz, memsz, align in PROGRAM.iter_unpack(table):
        if tag == PT_LOAD:
            if filesz > memsz or offset + filesz > size:
                return {"status": "UNKNOWN", "reason": "invalid_load_bounds"}
            if align < PAGE or align & (align - 1) or (addr - offset) % align:
                return {"status": "MISMATCH", "reason": "load_alignment", "alignment": align}
            loads.append((addr, addr + memsz, flags, align))
        elif tag == PT_GNU_RELRO and memsz:
            relro.append((addr, addr + memsz))
    if not loads:
        return {"status": "UNKNOWN", "reason": "no_load_segments"}
    for start, end in relro:
        if end % PAGE == 0:
            continue
        if not any(lo <= start < hi for lo, hi, _, _ in loads):
            return {"status": "UNKNOWN", "reason": "unmapped_relro"}
        # A read-only range may end in padding. Check for writable bytes on
        # the rest of the page, including an adjacent writable LOAD.
        page_end = end + PAGE - end % PAGE
        if any(flags & PF_W and max(end, lo) < min(hi, page_end) for lo, hi, flags, _ in loads):
            return {"status": "MISMATCH", "reason": "writable_data_after_relro"}
    return {"status": "MATCH", "min_load_alignment": min(item[3] for item in loads),
            "relro_segments": len(relro)}


def libraries(archive):
    rows = []
    seen = set()
    for item in archive.infolist():
        match = re.fullmatch(r"lib/(arm64-v8a|x86_64)/[^/]+\.so", item.filename)
        if not match:
            continue
        if item.filename in seen:
            raise ValueError("Duplicate native library path in APK.")
        seen.add(item.filename)
        try:
            with archive.open(item) as source:
                facts = headers(source, item.file_size, match[1])
        except (NotImplementedError, RuntimeError, EOFError, zlib.error, zipfile.BadZipFile):
            raise ValueError("Cannot read a native library from this APK.") from None
        rows.append({"path": item.filename, **facts})
    return rows
