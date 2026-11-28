"""Independent periodic LAN catalogue refresher."""
import subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    while True:
        for name in ('update.py','update_youtube.py'):
            try:
                subprocess.run([sys.executable,str(ROOT/'scripts'/name)],cwd=ROOT,timeout=540,check=False)
            except subprocess.TimeoutExpired:
                print('Refresh timed out:',name,flush=True)
        time.sleep(7200)
