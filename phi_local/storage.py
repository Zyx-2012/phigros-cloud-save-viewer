"""Encrypted local state. Windows DPAPI binds ciphertext to current OS user."""

import ctypes
import json
import os
import secrets
from ctypes import wintypes
from pathlib import Path

from cryptography.fernet import Fernet


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def dpapi(data: bytes, decrypt: bool = False) -> bytes:
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    result = Blob()
    library = ctypes.WinDLL("crypt32", use_last_error=True)
    function = library.CryptUnprotectData if decrypt else library.CryptProtectData
    function.argtypes = [
        ctypes.POINTER(Blob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(Blob),
    ]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("无法使用 Windows DPAPI 加密/解密本地数据")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel.LocalFree(result.data)


class LocalStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.path = self.root / "state.enc"

    def _crypt(self, data: bytes, decrypt: bool = False) -> bytes:
        if os.name == "nt":
            return dpapi(data, decrypt)
        # Portable fallback: file permissions only, key is adjacent. Not an OS vault.
        key = self.root / "local.key"
        if not key.exists():
            descriptor = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as output:
                output.write(Fernet.generate_key())
        cipher = Fernet(key.read_bytes())
        return cipher.decrypt(data) if decrypt else cipher.encrypt(data)

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self._crypt(self.path.read_bytes(), True))

    def save(self, state: dict):
        self.root.mkdir(parents=True, exist_ok=True)
        data = self._crypt(json.dumps(state, ensure_ascii=False, allow_nan=False).encode())
        temporary = self.root / (secrets.token_hex(8) + ".tmp")
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

    def clear(self):
        self.path.unlink(missing_ok=True)
