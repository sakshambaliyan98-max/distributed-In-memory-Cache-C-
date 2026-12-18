from pathlib import Path
import subprocess, os

root = Path(__file__).resolve().parent.parent
sources = [str(p) for folder in ('cache','protocol')
           for p in (root/'src'/folder).rglob('*.cpp')]
output = root/'sentinel'/('worker.exe' if os.name=='nt' else 'worker')
if __name__ == '__main__':
    subprocess.run(['g++','-std=c++17','-pthread','-O2',
                    '-I',str(root/'include'),str(root/'sentinel/worker.cpp'),
                    *sources,'-o',str(output)],check=True)
