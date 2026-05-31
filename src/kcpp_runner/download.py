from __future__ import annotations
import os, random, shutil, socket, subprocess, time, urllib.parse
from pathlib import Path
import requests
from tqdm.auto import tqdm
from .config import RuntimePaths
from .utils import chmod_exec, write_state
KOBOLDCPP_LATEST_URL = 'https://github.com/LostRuins/koboldcpp/releases/latest/download/koboldcpp-linux-x64'

def _filename_from_url(url: str) -> str:
    name = Path(urllib.parse.urlparse(url).path).name
    if not name: raise ValueError(f'Tidak bisa menentukan nama file dari URL: {url}')
    return name

def ensure_aria2c() -> None:
    if shutil.which('aria2c'):
        print('aria2c:', shutil.which('aria2c')); return
    print('aria2c belum ada. Install via apt...')
    subprocess.run(['bash','-lc','export DEBIAN_FRONTEND=noninteractive; sudo apt-get update -y -qq && sudo apt-get install -y -qq aria2'], check=True)
    print('aria2c:', shutil.which('aria2c'))

def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); return int(sock.getsockname()[1])

def _aria_rpc(port:int, secret:str, method:str, params:list|None=None, timeout:int=10):
    payload={'jsonrpc':'2.0','id':str(random.random()),'method':method,'params':[f'token:{secret}']+(params or [])}
    r=requests.post(f'http://127.0.0.1:{port}/jsonrpc',json=payload,timeout=timeout); r.raise_for_status(); data=r.json()
    if 'error' in data: raise RuntimeError(f"aria2 RPC error: {data['error']}")
    return data.get('result')

def download_requests_tqdm(url:str, dest:str|Path, *, token:str|None=None, force:bool=False) -> Path:
    dest=Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size>0 and not force:
        print(f'File sudah ada, skip: {dest} ({dest.stat().st_size/1024**3:.2f} GiB)'); return dest
    headers={}
    if token: headers['Authorization']=f'Bearer {token}'
    with requests.get(url,headers=headers,stream=True,allow_redirects=True,timeout=60) as r:
        r.raise_for_status(); total=int(r.headers.get('Content-Length') or 0) or None
        with open(dest,'wb') as f, tqdm(total=total,unit='B',unit_scale=True,unit_divisor=1024,desc=dest.name,mininterval=.5) as bar:
            for chunk in r.iter_content(8*1024*1024):
                if chunk: f.write(chunk); bar.update(len(chunk))
    return dest

def download_aria2_tqdm(url:str,dest:str|Path,*,token:str|None=None,force:bool=False,connections:int=16,split:int=16,min_split_size:str='64M') -> Path:
    ensure_aria2c(); dest=Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size>0 and not force:
        print(f'File sudah ada, skip: {dest} ({dest.stat().st_size/1024**3:.2f} GiB)'); return dest
    if force: dest.unlink(missing_ok=True); Path(str(dest)+'.aria2').unlink(missing_ok=True)
    port=_free_port(); secret=f'kcpp-{random.randrange(10**12,10**13)}'; log_path=dest.parent/f'.aria2-{dest.name}.log'
    daemon=subprocess.Popen(['aria2c','--enable-rpc=true','--rpc-listen-all=false',f'--rpc-listen-port={port}',f'--rpc-secret={secret}','--summary-interval=0','--console-log-level=warn','--quiet=true'],stdout=open(log_path,'w'),stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try: _aria_rpc(port,secret,'aria2.getVersion',[]); break
            except Exception:
                if daemon.poll() is not None: raise RuntimeError(f'aria2 daemon mati. Log: {log_path.read_text(errors="replace")}')
                time.sleep(.2)
        options={'dir':str(dest.parent),'out':dest.name,'continue':'true','max-connection-per-server':str(connections),'split':str(split),'min-split-size':min_split_size,'file-allocation':'none','allow-overwrite':'true','auto-file-renaming':'false'}
        if token: options['header']=[f'Authorization: Bearer {token}']
        gid=_aria_rpc(port,secret,'aria2.addUri',[[url],options])
        last=0; bar=None
        while True:
            st=_aria_rpc(port,secret,'aria2.tellStatus',[gid,['status','totalLength','completedLength','downloadSpeed','errorCode','errorMessage']])
            total=int(st.get('totalLength') or 0); completed=int(st.get('completedLength') or 0); speed=int(st.get('downloadSpeed') or 0)
            if bar is None:
                bar=tqdm(total=total or None,initial=completed,unit='B',unit_scale=True,unit_divisor=1024,desc=dest.name,mininterval=.5); last=completed
            else:
                if total and bar.total != total: bar.total=total
                if completed>last: bar.update(completed-last); last=completed
                if speed: bar.set_postfix_str(f'{speed/1024**2:.1f} MiB/s')
            if st.get('status')=='complete':
                if bar: bar.close()
                break
            if st.get('status')=='error':
                if bar: bar.close()
                raise RuntimeError(f"aria2 error: {st.get('errorCode')} {st.get('errorMessage')}")
            time.sleep(.5)
        return dest
    finally:
        try: _aria_rpc(port,secret,'aria2.shutdown',[],timeout=2)
        except Exception: pass
        if daemon.poll() is None: daemon.terminate()

def download_file(url:str,dest:str|Path,*,token:str|None=None,force:bool=False,backend:str='aria2')->Path:
    if backend=='aria2':
        try: return download_aria2_tqdm(url,dest,token=token,force=force)
        except Exception as exc:
            print(f'aria2+tqdm gagal: {exc}'); print('Fallback ke requests+tqdm.'); return download_requests_tqdm(url,dest,token=token,force=force)
    return download_requests_tqdm(url,dest,token=token,force=force)

def download_koboldcpp(*, paths:RuntimePaths|None=None, force:bool=False)->Path:
    paths=paths or RuntimePaths(); paths.make_dirs(); dest=paths.kobold_dir/'koboldcpp-linux-x64'
    path=download_file(KOBOLDCPP_LATEST_URL,dest,force=force,backend='aria2'); chmod_exec(path)
    print('KoboldCpp binary:', path); subprocess.run([str(path),'--version'],check=False); write_state(kobold_bin=str(path)); return path

def download_assets(*,model_url:str,mmproj_url:str='',model_name:str|None=None,mmproj_name:str|None=None,backend:str='aria2',force:bool=False,hf_token:str|None=None,paths:RuntimePaths|None=None)->dict:
    paths=paths or RuntimePaths(); paths.make_dirs(); token=hf_token or os.environ.get('HF_TOKEN','').strip() or None
    model_path=paths.model_dir/(model_name or _filename_from_url(model_url)); download_file(model_url,model_path,token=token,force=force,backend=backend)
    mmproj_path=None
    if mmproj_url and mmproj_url.strip():
        mmproj_path=paths.mmproj_dir/(mmproj_name or _filename_from_url(mmproj_url.strip())); download_file(mmproj_url.strip(),mmproj_path,token=token,force=force,backend=backend)
    result={'model_path':str(model_path),'mmproj_path':str(mmproj_path) if mmproj_path else '', 'vision_enabled':bool(mmproj_path)}
    write_state(**result,model_url=model_url,mmproj_url=mmproj_url); print(result); return result
