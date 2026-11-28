"""DuckStation's PS1 RAM, read and written from outside the emulator (Windows).

DuckStation exports a symbol named ``RAM`` from its executable for external tools (autosplitters, Cheat Engine): a
pointer to the emulated 2 MiB main RAM. We find the DuckStation process, read that pointer through the export table,
and use ``ReadProcessMemory`` / ``WriteProcessMemory`` on the buffer. Same method as ArsonAssassin's C#
Archipelago.Core (``DuckstationMemoryHelper.cs``), used by C2AP, S2AP and S3AP. Plain ``ctypes``, no extra packages.

The pointer is re-read on every poll: DuckStation can reallocate RAM when a game is stopped or another is booted.
"""
import ctypes
import struct
import sys
from ctypes import wintypes

from .memory import EmulatorUnavailable

RAM_SIZE = 0x200000
RAM_EXPORT = b"RAM"
PROCESS_PREFIX = "duckstation"

PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
STILL_ACTIVE = 259
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", ctypes.c_void_p),
        ("szModule", ctypes.c_wchar * 256),
        ("szExePath", ctypes.c_wchar * 260),
    ]


def _kernel32():
    if sys.platform != "win32":
        raise EmulatorUnavailable("The DuckStation client only runs on Windows (use Wine on Linux).")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
    k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
    k.Module32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MODULEENTRY32W)]
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = ctypes.c_void_p
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.ReadProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    k.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                     ctypes.POINTER(ctypes.c_size_t)]
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    return k


def find_processes(kernel32) -> list[tuple[int, str]]:
    """(pid, exe name) of every running DuckStation"""
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot in (None, INVALID_HANDLE_VALUE):
        return []
    found: list[tuple[int, str]] = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower().startswith(PROCESS_PREFIX):
                found.append((entry.th32ProcessID, entry.szExeFile))
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return found


def main_module_base(kernel32, pid: int) -> int | None:
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snapshot in (None, INVALID_HANDLE_VALUE):
        return None
    try:
        entry = MODULEENTRY32W()
        entry.dwSize = ctypes.sizeof(MODULEENTRY32W)
        if not kernel32.Module32FirstW(snapshot, ctypes.byref(entry)):
            return None
        return entry.modBaseAddr
    finally:
        kernel32.CloseHandle(snapshot)


def find_export(read, base: int, name: bytes) -> int | None:
    """Address of an exported symbol, from the PE export table of the module at ``base``.
    ``read(address, size) -> bytes`` reads the process."""
    e_lfanew = struct.unpack_from("<I", read(base + 0x3C, 4))[0]
    nt = read(base + e_lfanew, 0x108)
    if nt[:4] != b"PE\0\0":
        return None
    magic = struct.unpack_from("<H", nt, 24)[0]
    directory = 24 + (112 if magic == 0x20B else 96)  # PE32+ / PE32 optional header data directories
    export_rva, export_size = struct.unpack_from("<II", nt, directory)
    if not export_rva:
        return None
    header = read(base + export_rva, 40)
    function_count, name_count, functions_rva, names_rva, ordinals_rva = struct.unpack_from("<5I", header, 0x14)
    names = struct.unpack(f"<{name_count}I", read(base + names_rva, 4 * name_count))
    ordinals = struct.unpack(f"<{name_count}H", read(base + ordinals_rva, 2 * name_count))
    for name_rva, ordinal in zip(names, ordinals):
        if read(base + name_rva, len(name) + 1) == name + b"\0":
            if ordinal >= function_count:
                return None
            symbol_rva = struct.unpack_from("<I", read(base + functions_rva + 4 * ordinal, 4))[0]
            return base + symbol_rva
    return None


class DuckStationRam:
    """``memory.RawRam`` over a running DuckStation. ``attach`` first; any failure raises ``EmulatorUnavailable``
    and the caller attaches again later."""

    def __init__(self) -> None:
        self.kernel32 = None
        self.handle: int | None = None
        self.pid = 0
        self.exe = ""
        self.ram_symbol = 0
        self.ram_base = 0

    @property
    def attached(self) -> bool:
        return self.handle is not None

    def attach(self) -> None:
        """Find DuckStation and its RAM. Raises ``EmulatorUnavailable`` with a message for the player."""
        self.detach()
        if self.kernel32 is None:
            self.kernel32 = _kernel32()
        processes = find_processes(self.kernel32)
        if not processes:
            raise EmulatorUnavailable("DuckStation is not running.")
        pid, exe = processes[0]
        access = PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_LIMITED_INFORMATION
        handle = self.kernel32.OpenProcess(access, False, pid)
        if not handle:
            raise EmulatorUnavailable(f"Could not open {exe} (error {ctypes.get_last_error()}). "
                                      f"If DuckStation runs as administrator, run the client as administrator too.")
        self.handle, self.pid, self.exe = handle, pid, exe
        try:
            base = main_module_base(self.kernel32, pid)
            if not base:
                raise EmulatorUnavailable(f"Could not read the modules of {exe}.")
            symbol = find_export(self._read_process, base, RAM_EXPORT)
            if not symbol:
                raise EmulatorUnavailable(f"{exe} does not export RAM; this DuckStation build is not supported.")
            self.ram_symbol = symbol
            self.refresh()
        except EmulatorUnavailable:
            self.detach()
            raise

    def refresh(self) -> None:
        """Re-read the RAM pointer (it changes when DuckStation boots a game)"""
        base = struct.unpack("<Q", self._read_process(self.ram_symbol, 8))[0]
        if not base:
            raise EmulatorUnavailable("DuckStation has no game running.")
        self.ram_base = base

    def detach(self) -> None:
        if self.handle is not None and self.kernel32 is not None:
            self.kernel32.CloseHandle(self.handle)
        self.handle = None
        self.ram_base = 0

    def alive(self) -> bool:
        if self.handle is None:
            return False
        code = wintypes.DWORD()
        return bool(self.kernel32.GetExitCodeProcess(self.handle, ctypes.byref(code))) and code.value == STILL_ACTIVE

    def _read_process(self, address: int, size: int) -> bytes:
        if self.handle is None:
            raise EmulatorUnavailable("Not attached to DuckStation.")
        buffer = ctypes.create_string_buffer(size)
        done = ctypes.c_size_t()
        if not self.kernel32.ReadProcessMemory(self.handle, ctypes.c_void_p(address), buffer, size,
                                               ctypes.byref(done)) or done.value != size:
            raise EmulatorUnavailable(f"Reading DuckStation's memory failed (error {ctypes.get_last_error()}).")
        return buffer.raw

    def read_bytes(self, offset: int, size: int) -> bytes:
        if offset < 0 or offset + size > RAM_SIZE:
            raise ValueError(f"RAM range 0x{offset:X}+0x{size:X} out of bounds")
        return self._read_process(self.ram_base + offset, size)

    def write_bytes(self, offset: int, data: bytes) -> None:
        if offset < 0 or offset + len(data) > RAM_SIZE:
            raise ValueError(f"RAM range 0x{offset:X}+0x{len(data):X} out of bounds")
        if self.handle is None:
            raise EmulatorUnavailable("Not attached to DuckStation.")
        done = ctypes.c_size_t()
        if not self.kernel32.WriteProcessMemory(self.handle, ctypes.c_void_p(self.ram_base + offset), data, len(data),
                                                ctypes.byref(done)) or done.value != len(data):
            raise EmulatorUnavailable(f"Writing DuckStation's memory failed (error {ctypes.get_last_error()}).")
