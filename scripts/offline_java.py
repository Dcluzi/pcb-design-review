"""Linux-only launcher for the RC benchmark. Deny new sockets in the JVM."""
import ctypes as c
import errno
import os
import sys


def restrict():
    lib = c.CDLL('libseccomp.so.2')
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not ctx.value:
        raise RuntimeError('seccomp_init failed')
    for name in (b'socket', b'socketcall'):
        nr = lib.seccomp_syscall_resolve_name(name)
        if nr >= 0 and lib.seccomp_rule_add(ctx, 0x50000 | errno.EACCES, nr, 0):
            raise RuntimeError(f'Unable to deny {name!r}')
        if name == b'socket' and nr < 0:
            raise RuntimeError('Unknown socket syscall')
    if lib.seccomp_load(ctx):
        raise RuntimeError('Could not load socket filter')
    lib.seccomp_release(ctx)


if __name__ == '__main__':
    restrict()
    os.execv(sys.argv[1], sys.argv[1:])
