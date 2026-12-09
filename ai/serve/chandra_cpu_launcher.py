"""Pinned llama.cpp CPU launcher for the explicitly named Chandra Q4 variant."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):
            result.update(block)
    return result.hexdigest()


def local_path(root,name):
    if not isinstance(name,str) or not name or Path(name).is_absolute():
        raise ValueError('Runtime paths must be workspace-relative.')
    path=(root/name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Runtime path escapes workspace.')
    return path


def verify_runtime(lock,root=ROOT):
    if not isinstance(lock,dict) or lock.get('version')!='scanofy.chandra-cpu-runtime.v1':
        raise ValueError('Unsupported Chandra runtime lock.')
    if lock.get('variant')!='chandra_ocr2_q4_k_m_cpu' or lock.get('quantization')!='Q4_K_M':
        raise ValueError('This launcher requires the declared Q4 CPU variant.')
    model_root=local_path(root,lock.get('model_root'))
    expected={'chandra-ocr-2.Q4_K_M.gguf','chandra-ocr-2.mmproj-f16.gguf'}
    files=lock.get('model_files')
    if not isinstance(files,list) or len(files)!=2 or {f.get('name') for f in files if isinstance(f,dict)}!=expected:
        raise ValueError('Model and projector must both be explicit.')
    for item in files:
        path=model_root/item['name']
        if not path.is_file() or path.stat().st_size!=item.get('size') or digest(path)!=item.get('sha256'):
            raise ValueError('Model/projector is missing or has the wrong hash.')
    runtime=lock.get('runtime')
    if not isinstance(runtime,dict) or not isinstance(runtime.get('files'),dict) or not runtime['files']:
        raise ValueError('Runtime files must be hash-bound.')
    executable=local_path(root,runtime.get('executable'))
    if executable.name!='llama-server.exe' or not executable.is_file():
        raise ValueError('Pinned llama-server executable missing.')
    for name,expected_hash in runtime['files'].items():
        path=local_path(executable.parent,name)
        if not path.is_file() or digest(path)!=expected_hash:
            raise ValueError('Runtime file is missing or has the wrong hash.')
    if runtime['files'].get(executable.name)!=digest(executable):
        raise ValueError('Executable is not bound by runtime manifest.')
    return executable,model_root


def build_command(lock,*,root=ROOT,port=8011,threads=4,context=8192,tokens=1024,image_tokens=1024):
    values=[(port,1024,65535),(threads,1,8),(context,2048,32768),(tokens,16,4096),(image_tokens,64,2048)]
    if any(type(value) is not int or not low<=value<=high for value,low,high in values):
        raise ValueError('Invalid bounded CPU runtime limits.')
    if tokens>=context:
        raise ValueError('Generation budget must fit inside context.')
    executable,models=verify_runtime(lock,root)
    return [str(executable),'-m',str(models/'chandra-ocr-2.Q4_K_M.gguf'),
        '--mmproj',str(models/'chandra-ocr-2.mmproj-f16.gguf'),'--device','none','--n-gpu-layers','0',
        '--no-mmproj-offload','--mmproj-device','none','--no-op-offload','--fit','off',
        '--threads',str(threads),'--threads-batch',str(threads),'--parallel','1','--ctx-size',str(context),
        '--batch-size','256','--ubatch-size','128','--n-predict',str(tokens),'--image-min-tokens','64',
        '--image-max-tokens',str(image_tokens),'--reasoning','off','--jinja','--no-webui',
        '--alias','chandra-ocr-2-q4-k-m','--host','127.0.0.1','--port',str(port),'--timeout','600']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'ai/serve/chandra-cpu.lock.json')
    parser.add_argument('--port',type=int,default=8011)
    parser.add_argument('--threads',type=int,default=4)
    parser.add_argument('--context',type=int,default=8192)
    parser.add_argument('--tokens',type=int,default=1024)
    parser.add_argument('--image-tokens',type=int,default=1024)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    lock=json.loads(args.lock.read_text(encoding='utf-8'))
    command=build_command(lock,port=args.port,threads=args.threads,context=args.context,
        tokens=args.tokens,image_tokens=args.image_tokens)
    if args.verify_only:
        print(json.dumps({'variant':lock['variant'],'model_revision':lock['quantized_revision'],
            'runtime_verified':True,'inference_verified_by_this_command':False,'command':command},indent=2))
        return 0
    return run_command(command)


def run_command(command):
    process=subprocess.Popen(command,creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
    try:
        return process.wait()
    except KeyboardInterrupt:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        return 130


if __name__=='__main__':
    raise SystemExit(main())
