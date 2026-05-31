from __future__ import annotations
import json, re, subprocess, time, urllib.request
from pathlib import Path
from .config import RuntimePaths
from .download import download_file
from .utils import chmod_exec, get_secret_or_env, kill_pidfile, safe_secret_preview, tail, write_state
CLOUDFLARED_URL='https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64'
NGROK_URL='https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-amd64.zip'

def _ensure_cloudflared(paths:RuntimePaths)->Path:
    paths.make_dirs(); dest=paths.cloudflared_dir/'cloudflared'
    if not dest.exists(): download_file(CLOUDFLARED_URL,dest,backend='aria2',force=False); chmod_exec(dest)
    subprocess.run([str(dest),'--version'],check=False); return dest

def start_cloudflare_tunnel(*,port:int=5001,paths:RuntimePaths|None=None,timeout_s:int=90)->str:
    paths=paths or RuntimePaths(); cloudflared=_ensure_cloudflared(paths); pidfile=paths.base_dir/'cloudflared.pid'; logfile=paths.base_dir/'cloudflared.log'
    kill_pidfile(pidfile); subprocess.run(['bash','-lc',"pkill -f 'cloudflared tunnel' 2>/dev/null || true"],check=False); logfile.unlink(missing_ok=True)
    proc=subprocess.Popen([str(cloudflared),'tunnel','--url',f'http://127.0.0.1:{port}','--no-autoupdate'],stdout=open(logfile,'w'),stderr=subprocess.STDOUT); pidfile.write_text(str(proc.pid))
    pattern=re.compile(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com'); deadline=time.time()+timeout_s
    while time.time()<deadline:
        log=tail(logfile,200); match=pattern.search(log)
        if match:
            url=match.group(0); (paths.base_dir/'cloudflare_public_url.txt').write_text(url+'\n'); write_state(tunnel_provider='cloudflare',public_url=url); print('Cloudflare URL:',url); return url
        if proc.poll() is not None: print(log); raise RuntimeError('cloudflared process exited.')
        time.sleep(2)
    print(tail(logfile,200)); raise TimeoutError('Tidak menemukan trycloudflare URL.')

def _ensure_ngrok(paths:RuntimePaths)->Path:
    paths.make_dirs(); ngrok_bin=paths.ngrok_dir/'ngrok'
    if not ngrok_bin.exists():
        zip_path=paths.ngrok_dir/'ngrok.zip'; download_file(NGROK_URL,zip_path,backend='aria2',force=False); subprocess.run(['unzip','-o',str(zip_path),'-d',str(paths.ngrok_dir)],check=True); chmod_exec(ngrok_bin)
    subprocess.run([str(ngrok_bin),'version'],check=False); return ngrok_bin

def start_ngrok_tunnel(*,port:int=5001,secret_name:str='ngrok',paths:RuntimePaths|None=None,timeout_s:int=60)->str:
    paths=paths or RuntimePaths(); ngrok=_ensure_ngrok(paths); token=get_secret_or_env(secret_name).strip()
    if ' ' in token or '\n' in token or len(token)<20: raise ValueError(f'Format ngrok token mencurigakan: {safe_secret_preview(token)}')
    subprocess.run([str(ngrok),'config','add-authtoken',token],stdout=subprocess.DEVNULL,check=True)
    pidfile=paths.base_dir/'ngrok.pid'; logfile=paths.base_dir/'ngrok.log'; kill_pidfile(pidfile); subprocess.run(['bash','-lc',"pkill -f 'ngrok http' 2>/dev/null || true"],check=False); logfile.unlink(missing_ok=True)
    proc=subprocess.Popen([str(ngrok),'http',str(port),'--log=stdout'],stdout=open(logfile,'w'),stderr=subprocess.STDOUT); pidfile.write_text(str(proc.pid)); deadline=time.time()+timeout_s
    while time.time()<deadline:
        try:
            with urllib.request.urlopen('http://127.0.0.1:4040/api/tunnels',timeout=3) as r: data=json.load(r)
            for t in data.get('tunnels',[]):
                url=t.get('public_url','')
                if url.startswith('https://'):
                    (paths.base_dir/'ngrok_public_url.txt').write_text(url+'\n'); write_state(tunnel_provider='ngrok',public_url=url); print('ngrok URL:',url); return url
        except Exception: pass
        if proc.poll() is not None: print(tail(logfile,160)); raise RuntimeError('ngrok process exited.')
        time.sleep(2)
    print(tail(logfile,160)); raise TimeoutError('Tidak menemukan ngrok URL.')

def stop_tunnels(paths:RuntimePaths|None=None)->None:
    paths=paths or RuntimePaths(); kill_pidfile(paths.base_dir/'cloudflared.pid'); kill_pidfile(paths.base_dir/'ngrok.pid'); subprocess.run(['bash','-lc',"pkill -f 'cloudflared tunnel' 2>/dev/null || true"],check=False); subprocess.run(['bash','-lc',"pkill -f 'ngrok http' 2>/dev/null || true"],check=False); print('Tunnels stopped.')
