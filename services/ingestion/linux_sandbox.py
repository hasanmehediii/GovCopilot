"""Irreversibly restrict the Linux parser and OCR descendants before opening a PDF."""

import ctypes
import errno
import os
import platform
import shutil
import struct
import sysconfig
from pathlib import Path


def restrict_parser(pdf: Path, scratch: Path):
    if platform.machine().lower() not in {"x86_64", "aarch64"}:
        raise RuntimeError("Unsupported Linux sandbox architecture.")
    libc = ctypes.CDLL(None, use_errno=True)

    def checked(value):
        if value < 0:
            raise OSError(ctypes.get_errno(), "Cannot establish PDF sandbox")
        return value

    # Landlock ABI 3 includes file truncation. The syscall numbers below are
    # shared by the two supported architectures.
    version = checked(libc.syscall(444, 0, 0, 1))
    if version < 3:
        raise RuntimeError("PDF extraction requires Landlock ABI 3 or newer.")
    access = (1 << 15) - 1
    ruleset = checked(libc.syscall(444, ctypes.byref(ctypes.c_uint64(access)), 8, 0))
    read = (1 << 2) | (1 << 3)
    try:

        def allow(path, rights):
            if not path.exists():
                return
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                # struct landlock_path_beneath_attr is packed (u64 + s32).
                if not path.is_dir():
                    rights &= 1 | (1 << 1) | (1 << 2) | (1 << 14)
                attr = struct.pack("=Qi", rights, fd)
                checked(libc.syscall(445, ruleset, 1, attr, 0))
            finally:
                os.close(fd)

        root = Path(__file__).resolve().parents[2]
        for path in ("/usr/lib", "/usr/lib64", "/lib", "/lib64", "/usr/local/lib"):
            allow(Path(path), read | 1)
        for key in ("stdlib", "platstdlib", "purelib", "platlib"):
            allow(Path(sysconfig.get_path(key)), read)
        if binary := shutil.which("tesseract"):
            allow(Path(binary).resolve(), read | 1)
        for path in (
            root / "services",
            pdf,
            Path("/etc/ld.so.cache"),
            Path("/etc/fonts"),
            Path("/usr/share/fonts"),
            Path("/usr/share/tesseract-ocr"),
            Path("/usr/share/tessdata"),
            root / "data/tessdata",
            root / "eval/results/experiments/ocr/tessdata",
        ):
            allow(path, read)
        if prefix := os.environ.get("TESSDATA_PREFIX"):
            allow(Path(prefix), read)
        allow(Path("/dev/null"), (1 << 1) | (1 << 2))
        # Read/write regular files and directories only within this invocation.
        allow(scratch, read | (1 << 1) | (1 << 4) | (1 << 5) | (1 << 7) | (1 << 8) | (1 << 14))
        checked(libc.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
        checked(libc.syscall(446, ruleset, 0))
    finally:
        os.close(ruleset)

    seccomp = ctypes.CDLL("libseccomp.so.2")
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_load.argtypes = [ctypes.c_void_p]
    seccomp.seccomp_rule_add.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    context = seccomp.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not context:
        raise RuntimeError("Cannot initialize PDF sandbox filter.")
    try:
        for name in (
            "socket",
            "socketpair",
            "setsid",
            "setpgid",
            "unshare",
            "setns",
            "mount",
            "ptrace",
            "process_vm_readv",
            "process_vm_writev",
            "pidfd_getfd",
            "io_uring_setup",
            "open_by_handle_at",
            "bpf",
            "keyctl",
            "add_key",
            "request_key",
            # Landlock ABI 3 mediates file contents but not changes to metadata.
            "chmod",
            "fchmod",
            "fchmodat",
            "fchmodat2",
            "chown",
            "lchown",
            "fchown",
            "fchownat",
            "utime",
            "utimes",
            "futimesat",
            "utimensat",
            "setxattr",
            "lsetxattr",
            "fsetxattr",
            "removexattr",
            "lremovexattr",
            "fremovexattr",
        ):
            number = seccomp.seccomp_syscall_resolve_name(name.encode("ascii"))
            if name == "fchmodat2" and number == -1:
                number = 452  # Also used on kernels newer than the installed libseccomp.
            if number < -1:
                continue  # libseccomp pseudo-number: syscall absent on this architecture.
            if number == -1 or seccomp.seccomp_rule_add(context, 0x50000 | errno.EPERM, number, 0):
                raise RuntimeError("Cannot configure PDF sandbox filter.")
        if seccomp.seccomp_load(context):
            raise RuntimeError("Cannot install PDF sandbox filter.")
    finally:
        seccomp.seccomp_release(context)
