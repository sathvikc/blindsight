"""Linux research-only subprocess guard: deny socket creation and network I/O."""
import ctypes,errno,os,resource,sys

lib=ctypes.CDLL("libseccomp.so.2",use_errno=True)
lib.seccomp_init.argtypes=[ctypes.c_uint32];lib.seccomp_init.restype=ctypes.c_void_p
lib.seccomp_syscall_resolve_name.argtypes=[ctypes.c_char_p];lib.seccomp_syscall_resolve_name.restype=ctypes.c_int
lib.seccomp_rule_add.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_int,ctypes.c_uint]
lib.seccomp_load.argtypes=[ctypes.c_void_p];lib.seccomp_release.argtypes=[ctypes.c_void_p]
ctx=lib.seccomp_init(0x7fff0000) # default allow, this is NOT a filesystem sandbox
if not ctx:raise RuntimeError("seccomp unavailable")
for name in ("socket","socketpair","connect","sendto","sendmsg","sendmmsg","io_uring_setup"):
    number=lib.seccomp_syscall_resolve_name(name.encode())
    if number<0 or lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,number,0)!=0:
        raise RuntimeError("cannot install network denial: "+name)
if lib.seccomp_load(ctx)!=0:raise RuntimeError("cannot load network denial")
lib.seccomp_release(ctx)
resource.setrlimit(resource.RLIMIT_CPU,(30,30))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024*1024,16*1024*1024))
os.execvp(sys.argv[1],sys.argv[1:])
