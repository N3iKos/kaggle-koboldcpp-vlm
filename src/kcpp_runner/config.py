from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

@dataclass
class RuntimePaths:
    base_dir: Path = Path('/kaggle/working')
    downloads_dir: Path = Path('/kaggle/working/downloads')
    kobold_dir: Path = Path('/kaggle/working/koboldcpp')
    model_dir: Path = Path('/kaggle/working/models')
    mmproj_dir: Path = Path('/kaggle/working/mmproj')
    cloudflared_dir: Path = Path('/kaggle/working/cloudflared')
    ngrok_dir: Path = Path('/kaggle/working/ngrok')
    log_path: Path = Path('/kaggle/working/koboldcpp.log')
    pid_path: Path = Path('/kaggle/working/koboldcpp.pid')
    def make_dirs(self) -> None:
        for p in [self.downloads_dir,self.kobold_dir,self.model_dir,self.mmproj_dir,self.cloudflared_dir,self.ngrok_dir]: p.mkdir(parents=True, exist_ok=True)

@dataclass
class AssetConfig:
    model_url: str
    mmproj_url: str = ''
    model_name: str | None = None
    mmproj_name: str | None = None
    backend: Literal['aria2','requests'] = 'aria2'
    force: bool = False

@dataclass
class KoboldConfig:
    profile: Literal['stable','speed','custom'] = 'stable'
    host: str = '0.0.0.0'
    port: int = 5001
    context_size: int = 2048
    batch_size: int = 128
    threads: int = 4
    blas_threads: int = 4
    parallel_requests: int = 1
    use_cuda: bool = True
    cuda_visible_devices: str = '0,1'
    gpu_layers: int | None = None
    tensor_split: tuple[int, int] = (1, 1)
    mmproj_cpu: bool = True
    vision_max_res: int = 1024
    vision_min_tokens: int | None = None
    vision_max_tokens: int | None = None
    jinja: bool = True
    jinja_think: Literal['default','true','false'] = 'false'
    flash_attention: bool | None = None
    no_mmap: bool | None = None
    quiet: bool = True
    password: str | None = None
    def resolved_gpu_layers(self) -> int:
        if self.gpu_layers is not None: return self.gpu_layers
        return 999 if self.profile == 'speed' else -1
    def resolved_batch_size(self) -> int:
        return 512 if self.profile == 'speed' and self.batch_size == 128 else self.batch_size
    def resolved_flash_attention(self) -> bool:
        return self.profile == 'speed' if self.flash_attention is None else self.flash_attention
    def resolved_no_mmap(self) -> bool:
        return self.profile == 'speed' if self.no_mmap is None else self.no_mmap

def load_preset(name: str, presets_path: str | Path = 'examples/model_presets.json') -> dict:
    path = Path(presets_path)
    if not path.exists():
        candidate = Path('/kaggle/working/kaggle-koboldcpp-vlm/examples/model_presets.json')
        if candidate.exists(): path = candidate
    data = json.loads(path.read_text(encoding='utf-8'))
    if name not in data: raise KeyError(f"Preset {name!r} tidak ditemukan. Pilihan: {', '.join(data)}")
    return data[name]
