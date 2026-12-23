import ctypes
import os
import time

__all__ = ["supertimer", "supertimer_ns", "frequency"]

NS = 1_000_000_000
freq = 0

if os.name == "nt":
    class LARGE_INTEGER(ctypes.Union):
        _fields_ = [("QuadPart", ctypes.c_longlong)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=False)
    qpf = k32.QueryPerformanceFrequency
    qpc = k32.QueryPerformanceCounter
    qpf.argtypes = [ctypes.POINTER(LARGE_INTEGER)]
    qpf.restype = ctypes.c_int
    qpc.argtypes = [ctypes.POINTER(LARGE_INTEGER)]
    qpc.restype = ctypes.c_int

    f = LARGE_INTEGER()
    b = LARGE_INTEGER()
    if qpf(ctypes.byref(f)) and f.QuadPart > 0 and qpc(ctypes.byref(b)):
        freq = int(f.QuadPart)
        base = int(b.QuadPart)

        def supertimer_ns():
            c = LARGE_INTEGER()
            if not qpc(ctypes.byref(c)):
                raise OSError("QueryPerformanceCounter failed")
            return (c.QuadPart - base) * NS // freq

        def supertimer():
            return supertimer_ns() / NS

frequency = freq

if not freq:
    base_ns = time.perf_counter_ns()

    def supertimer_ns():
        return time.perf_counter_ns() - base_ns

    def supertimer():
        return supertimer_ns() / NS
