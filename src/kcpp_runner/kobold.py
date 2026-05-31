from __future__ import annotations
import os, subprocess, time, urllib.request
from pathlib import Path
from tqdm.auto import tqdm
from .config import KoboldConfig, RuntimePaths
from .utils import kill_pidfile, read_state, tail, write_state

def _build_cmd(config:KoboldConfig,*,kobold_bin:Path,model_path:Path,mmproj_path:Path|None)->list[str]:
    cmd=[str(kobold_bin),'--model',str(model_path),'--host',config.host,'--port',str(config.port),'--contextsize',str(config.context_size),'--batchsize',str(config.resolved_batch_size()),'--threads',str(config.threads),'--blasthreads',str(config.blas_threads),'--parallelrequests',str(config.parallel_requests),'--gpulayers',str(config.resolved_gpu_layers()),'--tensor_split',str(config.tensor_split[0]),str(config.tensor_split[1]),'--skiplauncher']
    if config.use_cuda:
        if config.profile=='speed': cmd += ['--usecublas','0','1','normal','mmq','rowsplit']
        else: cmd.append('--usecuda')
    if mmproj_path and mmproj_path.exists():
        cmd += ['--mmproj',str(mmproj_path)]
        if config.mmproj_cpu: cmd.append('--mmprojcpu')
        if config.vision_max_res: cmd += ['--visionmaxres',str(config.vision_max_res)]
        if config.vision_min_tokens is not None: cmd += ['--visionmintokens',str(config.vision_min_tokens)]
        if config.vision_max_tokens is not None: cmd += ['--visionmaxtokens',str(config.vision_max_tokens)]
    if config.jinja:
        cmd.append('--jinja'); cmd += ['--jinjathink',config.jinja_think]
    if config.resolved_flash_attention(): cmd.append('--flashattention')
    if config.resolved_no_mmap(): cmd.append('--nommap')
    if config.password: cmd += ['--password',config.password]
    if config.quiet: cmd.append('--quiet')
    return cmd

def stop_koboldcpp(*, paths:RuntimePaths|None=None)->None:
    paths=paths or RuntimePaths(); kill_pidfile(paths.pid_path); subprocess.run(['bash','-lc','pkill -f koboldcpp-linux-x64 2>/dev/null || true'],check=False); print('KoboldCpp stopped.')

def start_koboldcpp(config:KoboldConfig,*,paths:RuntimePaths|None=None)->int:
    paths=paths or RuntimePaths(); paths.make_dirs(); state=read_state()
    kobold_bin=Path(state.get('kobold_bin',str(paths.kobold_dir/'koboldcpp-linux-x64'))); model_path=Path(state.get('model_path','')); mmproj_raw=state.get('mmproj_path',''); mmproj_path=Path(mmproj_raw) if mmproj_raw else None
    if not kobold_bin.exists(): raise FileNotFoundError('KoboldCpp binary belum ada. Jalankan download_koboldcpp() dulu.')
    if not model_path.exists(): raise FileNotFoundError('Model belum ada. Jalankan download_assets() dulu.')
    stop_koboldcpp(paths=paths); paths.log_path.unlink(missing_ok=True)
    cmd=_build_cmd(config,kobold_bin=kobold_bin,model_path=model_path,mmproj_path=mmproj_path); env=os.environ.copy(); env['CUDA_VISIBLE_DEVICES']=config.cuda_visible_devices
    proc=subprocess.Popen(cmd,stdout=open(paths.log_path,'w'),stderr=subprocess.STDOUT,env=env); paths.pid_path.write_text(str(proc.pid))
    write_state(kobold_pid=proc.pid,kobold_port=config.port,kobold_host=config.host,kobold_log=str(paths.log_path),kobold_profile=config.profile,model_path=str(model_path),mmproj_path=str(mmproj_path) if mmproj_path else '')
    print('KoboldCpp started.'); print('PID:',proc.pid); print('Profile:',config.profile); print('Log:',paths.log_path); print('Command:'); print(' '.join(cmd)); return proc.pid

def _probe_ready(port:int)->bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=3) as response: return response.status==200
    except Exception: return False

def wait_for_kobold_ready(config:KoboldConfig,*,paths:RuntimePaths|None=None,timeout_s:int=900)->bool:
    paths=paths or RuntimePaths(); stages=[('metadata',['print_info:','general.name']),('model tensors',['load_tensors: loading model tensors','load_all_data']),('kv cache',['llama_kv_cache','sched_reserve']),('mmproj',['clip_model_loader','has vision encoder','load_hparams: projector'])]
    seen=set(); start=time.time(); pid=int(paths.pid_path.read_text().strip())
    with tqdm(total=len(stages)+1,desc='KoboldCpp startup',unit='stage') as bar:
        last_count=0
        while time.time()-start < timeout_s:
            alive=subprocess.run(['bash','-lc',f'kill -0 {pid} 2>/dev/null'],check=False).returncode==0
            if not alive: print(tail(paths.log_path,240)); return False
            log=tail(paths.log_path,280)
            for stage,patterns in stages:
                if stage not in seen and any(p in log for p in patterns): seen.add(stage)
            if _probe_ready(config.port): seen.add('ready')
            count=len(seen)
            if count>last_count:
                bar.update(count-last_count); last_count=count; bar.set_postfix_str(','.join(sorted(seen))[-80:])
            if 'ready' in seen:
                write_state(kobold_ready=True,local_webui=f'http://127.0.0.1:{config.port}'); return True
            time.sleep(3)
    print(tail(paths.log_path,240)); return False

def print_status(*,paths:RuntimePaths|None=None,lines:int=120)->None:
    paths=paths or RuntimePaths(); print('===== PROCESS ====='); subprocess.run(['bash','-lc',"ps -eo pid,ppid,pcpu,pmem,etime,cmd | grep -E 'koboldcpp|PID' | grep -v grep || true"],check=False)
    print('\n===== GPU ====='); subprocess.run(['bash','-lc','nvidia-smi --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv,noheader || true'],check=False)
    print('\n===== LOG TAIL ====='); print(tail(paths.log_path,lines))
