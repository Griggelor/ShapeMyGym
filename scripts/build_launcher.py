"""Rebuild our x64 console host using GNU binutils on Linux. No remote downloads."""
import os
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / 'runtime' / 'python.exe'
target.parent.mkdir(exist_ok=True)
def run(*a):
    subprocess.run(a,check=True)
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    libs=[]
    for lib,syms in [('kernel32','GetCommandLineW ExitProcess'),('shell32','CommandLineToArgvW'),('python313','Py_Main')]:
     Path(lib+'.def').write_text('LIBRARY '+lib+'.dll\nEXPORTS\n'+'\n'.join(syms.split())+'\n')
     Path(lib+'.s').write_text('.text\n'+''.join('.global '+s+'\n'+s+': ret\n' for s in syms.split()))
     run('as','--64',lib+'.s','-o',lib+'.obj')
     run('objcopy','-O','pe-x86-64',lib+'.obj',lib+'.o')
     run('ld','-mi386pep','--shared','--entry','0','--out-implib',lib+'.a','-o',lib+'.stub',lib+'.def',lib+'.o')
     libs.append(lib+'.a')
    run('as','--64',root/'scripts'/'winmain.S','-o','entry.obj')
    run('objcopy','-O','pe-x86-64','entry.obj','entry.o')
    run('ld','-mi386pep','--subsystem','console','--entry','start','--nxcompat','--dynamicbase','--no-insert-timestamp','-s','-o',target,'entry.o',*libs)
    os.chdir(root)
