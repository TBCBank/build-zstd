"""Load a freshly built zstd shared library and sanity-check it.

Usage: ZSTD_REF=v1.6.0 python smoke_test.py path/to/libzstd.so|libzstd.dylib|zstd.dll
"""
import ctypes
import os
import platform
import sys

path = os.path.abspath(sys.argv[1])
expected = os.environ["ZSTD_REF"].removeprefix("v")
print(f"Python {platform.python_version()} ({platform.machine()}), loading {path}")

lib = ctypes.CDLL(path)

lib.ZSTD_versionString.restype = ctypes.c_char_p
version = lib.ZSTD_versionString().decode()
if version != expected:
    sys.exit(f"version mismatch: library reports {version}, expected {expected}")


class Bounds(ctypes.Structure):
    _fields_ = [("error", ctypes.c_size_t), ("lower", ctypes.c_int), ("upper", ctypes.c_int)]


ZSTD_c_nbWorkers = 400
lib.ZSTD_cParam_getBounds.restype = Bounds
lib.ZSTD_cParam_getBounds.argtypes = [ctypes.c_int]
workers = lib.ZSTD_cParam_getBounds(ZSTD_c_nbWorkers)
if workers.upper <= 0:
    sys.exit("library was built without multithreading support")

size_t, vp = ctypes.c_size_t, ctypes.c_void_p
lib.ZSTD_compressBound.restype = size_t
lib.ZSTD_compressBound.argtypes = [size_t]
lib.ZSTD_compress.restype = size_t
lib.ZSTD_compress.argtypes = [vp, size_t, vp, size_t, ctypes.c_int]
lib.ZSTD_decompress.restype = size_t
lib.ZSTD_decompress.argtypes = [vp, size_t, vp, size_t]
lib.ZSTD_isError.restype = ctypes.c_uint
lib.ZSTD_isError.argtypes = [size_t]

src = b"build-zstd smoke test " * 4096
cap = lib.ZSTD_compressBound(len(src))
comp = ctypes.create_string_buffer(cap)
n = lib.ZSTD_compress(comp, cap, src, len(src), 19)
if lib.ZSTD_isError(n):
    sys.exit("ZSTD_compress failed")
out = ctypes.create_string_buffer(len(src))
m = lib.ZSTD_decompress(out, len(src), comp, n)
if lib.ZSTD_isError(m) or out.raw[:m] != src:
    sys.exit("round-trip mismatch")
print(f"OK: zstd {version}, up to {workers.upper} worker threads, {len(src)} -> {n} bytes")
