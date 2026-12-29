"""Ephemeral Linux namespace with system GL libraries omitted, no host changes."""
import argparse,json,pathlib,re,subprocess,sys
P=pathlib.Path
parser=argparse.ArgumentParser()
parser.add_argument("gui_env",type=P)
parser.add_argument("headless_env",type=P)
parser.add_argument("chart",type=P)
args=parser.parse_args()
root=P.cwd().resolve()
envs={"gui":args.gui_env.resolve(),"headless":args.headless_env.resolve()}
chart=args.chart.resolve()
libs=set()
# Discover system libraries from same environments and Python standard
# extension modules. Only /usr/lib/x86_64-linux-gnu is shadowed.
for env in envs.values():
    files=list((env/'lib/python3.12/site-packages').rglob('*.so'))+[env/'bin/python3.12']
    for f in files:
        out=subprocess.run(['ldd',str(f)],capture_output=True,text=True).stdout
        for path in re.findall(r'(/[\w.+-]+(?:/[\w.+-]+)+)',out):
            if path.startswith(('/lib/x86_64-linux-gnu/','/usr/lib/x86_64-linux-gnu/')):
                libs.add(path.rsplit('/',1)[1])
libs.add('ld-linux-x86-64.so.2')
# Also include runtime stdlib extensions to avoid removing unrelated
# library dependencies needed by import, CLI and JSON.
for f in P(sys.base_prefix+'/lib/python3.12/lib-dynload').glob('*.so'):
    out=subprocess.run(['ldd',str(f)],capture_output=True,text=True).stdout
    for path in re.findall(r'(/[\w.+-]+(?:/[\w.+-]+)+)',out):
        if path.startswith(('/lib/x86_64-linux-gnu/','/usr/lib/x86_64-linux-gnu/')):
            libs.add(path.rsplit('/',1)[1])
exclude={x for x in libs if x.startswith(('libGL.so','libGLX','libGLdispatch'))}
libdir='/usr/lib/x86_64-linux-gnu'
args=['bwrap','--ro-bind','/','/','--tmpfs',libdir,'--dev','/dev','--proc','/proc']
for lib in sorted(libs-exclude):
    p=f'{libdir}/{lib}'
    if P(p).exists():args.extend(['--ro-bind',p,p])
src=chart
res={'excluded':sorted(exclude),'num_system_libs':len(libs-exclude),'environment':'isolated Linux mount namespace; not full minimal distro'}
for name,env in envs.items():
    cmd=[str(env/'bin/python'),'-I','-c',f'import cv2,blindsight,json;print(cv2.__version__); print(json.dumps(blindsight.extract({str(src)!r},modules=["stats"]).to_json()["modules"]["stats"],sort_keys=True))']
    # Check absence in same child before importing.
    shell=['/bin/sh','-c','test ! -e /lib/x86_64-linux-gnu/libGL.so.1 || exit 9; exec "$@"','sh',*cmd]
    p=subprocess.run(args+shell,capture_output=True,text=True)
    res[name]={'exit':p.returncode,'stdout':p.stdout,'stderr':p.stderr.replace(str(root),'<workspace>')}
print(json.dumps(res,indent=2))

