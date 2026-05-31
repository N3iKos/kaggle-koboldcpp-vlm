from __future__ import annotations
import base64, io, json, urllib.error, urllib.request
from PIL import Image, ImageDraw

def _request_json(url:str,payload:dict,timeout:int=180)->tuple[int|None,str]:
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=timeout) as r: return r.status, r.read().decode('utf-8',errors='replace')
    except urllib.error.HTTPError as e: return e.code, e.read().decode('utf-8',errors='replace')
    except Exception as e: return None, repr(e)

def _get(url:str,timeout:int=30)->tuple[int|None,str]:
    try:
        with urllib.request.urlopen(url,timeout=timeout) as r: return r.status, r.read().decode('utf-8',errors='replace')
    except Exception as e: return None, repr(e)

def _test_image_data_url()->str:
    image=Image.new('RGB',(224,224),(255,255,255)); draw=ImageDraw.Draw(image); draw.rectangle([48,56,176,168],outline=(0,0,0),width=5); draw.text((72,98),'TEST',fill=(0,0,0))
    buf=io.BytesIO(); image.save(buf,format='PNG'); return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()

def test_openai_chat(base_url:str='http://127.0.0.1:5001',*,max_tokens:int=64)->str:
    url=base_url.rstrip('/')+'/v1/chat/completions'; payload={'model':'local','messages':[{'role':'user','content':'Say hello in one short sentence.'}],'max_tokens':max_tokens,'temperature':0.7}
    status,body=_request_json(url,payload,timeout=180); print('POST',url,'->',status); print(body[:3000]); return body

def test_openai_vision(base_url:str='http://127.0.0.1:5001',*,max_tokens:int=128)->str:
    url=base_url.rstrip('/')+'/v1/chat/completions'; payload={'model':'local','messages':[{'role':'user','content':[{'type':'text','text':'Describe this image briefly.'},{'type':'image_url','image_url':{'url':_test_image_data_url()}}]}],'max_tokens':max_tokens,'temperature':0.2}
    status,body=_request_json(url,payload,timeout=240); print('POST',url,'->',status); print(body[:5000]); return body

def test_kobold_local(port:int=5001,*,run_vision:bool=False)->None:
    base=f'http://127.0.0.1:{port}'
    for path in ['/','/api/v1/model','/api/v1/config/max_context_length','/v1/models']:
        status,body=_get(base+path); print(f'\nGET {path} -> {status}'); print(body[:2000])
    print('\n===== CHAT TEST ====='); test_openai_chat(base)
    if run_vision:
        print('\n===== VISION TEST ====='); test_openai_vision(base)
