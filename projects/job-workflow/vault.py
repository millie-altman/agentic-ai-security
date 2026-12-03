"""Windows user-scoped encryption for workflow files."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import tempfile


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protect(data, purpose, *, decrypt=False):
    if os.name != "nt":
        raise ValueError("The encrypted workflow requires Windows DPAPI.")
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    operation.argtypes = [
        ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
    ]
    operation.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    source = ctypes.create_string_buffer(data)
    context = ctypes.create_string_buffer(purpose)
    input_blob = Blob(len(data), ctypes.addressof(source))
    entropy = Blob(len(purpose), ctypes.addressof(context))
    output = Blob()
    try:
        if not operation(ctypes.byref(input_blob), None, ctypes.byref(entropy),
                         None, None, 1, ctypes.byref(output)):
            code = ctypes.get_last_error()
            raise ValueError(f"Windows could not process this encrypted record (error {code}). "
                             "Use a normal Windows session under the original account.")
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.memset(source, 0, len(source))
        if output.data:
            if decrypt:
                ctypes.memset(output.data, 0, output.size)
            kernel.LocalFree(output.data)


def encrypted_path(path):
    return path.with_name(path.name + ".dpapi")


def purpose(path):
    return f"job-workflow/v1/{path.parent.name}/{path.name}".encode("utf-8")


def read(path):
    return protect(encrypted_path(path).read_bytes(), purpose(path), decrypt=True)


def exists(path):
    return encrypted_path(path).is_file()


def write(path, content, *, replace=False):
    ciphertext = protect(content.encode("utf-8"), purpose(path))
    destination = encrypted_path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write(ciphertext)
            output.flush()
            os.fsync(output.fileno())
        if replace:
            temporary.replace(destination)
        else:
            temporary.rename(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
