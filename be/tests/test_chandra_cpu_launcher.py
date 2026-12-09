import hashlib
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from ai.serve.chandra_cpu_launcher import build_command,verify_runtime


def fixture(tmp_path):
    models=tmp_path/'models'
    runtime=tmp_path/'runtime'
    models.mkdir()
    runtime.mkdir()
    files=[]
    for name in ['chandra-ocr-2.Q4_K_M.gguf','chandra-ocr-2.mmproj-f16.gguf']:
        path=models/name
        path.write_bytes(name.encode())
        files.append({'name':name,'size':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    path=runtime/'llama-server.exe'
    path.write_bytes(b'fixture, never executed')
    return {'version':'scanofy.chandra-cpu-runtime.v1','variant':'chandra_ocr2_q4_k_m_cpu','quantization':'Q4_K_M',
        'model_root':'models','model_files':files,'runtime':{'executable':'runtime/llama-server.exe',
        'files':{'llama-server.exe':hashlib.sha256(path.read_bytes()).hexdigest()}}}


def test_command_is_cpu_localhost_bounded_and_explicit_variant(tmp_path):
    lock=fixture(tmp_path)
    cmd=build_command(lock,root=tmp_path,port=12345)
    assert cmd[cmd.index('--host')+1]=='127.0.0.1'
    assert cmd[cmd.index('--device')+1]=='none'
    assert cmd[cmd.index('--n-gpu-layers')+1]=='0'
    assert '--no-mmproj-offload' in cmd and '--no-webui' in cmd
    assert cmd[cmd.index('--parallel')+1]=='1'
    assert cmd[cmd.index('--alias')+1]=='chandra-ocr-2-q4-k-m'


@pytest.mark.parametrize('change',['model_hash','runtime_hash','escape','missing_projector','wrong_variant'])
def test_invalid_lock_cannot_launch(tmp_path,change):
    lock=fixture(tmp_path)
    if change=='model_hash':
        lock['model_files'][0]['sha256']='bad'
    elif change=='runtime_hash':
        lock['runtime']['files']['llama-server.exe']='bad'
    elif change=='escape':
        lock['model_root']='../outside'
    elif change=='missing_projector':
        lock['model_files'].pop()
    else:
        lock['variant']='chandra-original'
    with pytest.raises(ValueError):
        verify_runtime(lock,tmp_path)


@pytest.mark.parametrize('kwargs',[{'port':80},{'threads':True},{'threads':64},{'context':100000},{'tokens':8192}])
def test_runtime_limits_rejected_before_start(tmp_path,kwargs):
    with pytest.raises(ValueError):
        build_command(fixture(tmp_path),root=tmp_path,**kwargs)


@pytest.mark.parametrize('needs_kill',[False,True])
def test_ctrl_c_stops_only_the_owned_server(monkeypatch,needs_kill):
    import subprocess
    from ai.serve import chandra_cpu_launcher as launcher
    class Owned:
        calls=0
        terminated=False
        killed=False
        def wait(self,timeout=None):
            self.calls+=1
            if self.calls==1:
                raise KeyboardInterrupt()
            if self.calls==2 and needs_kill:
                raise subprocess.TimeoutExpired('fixture',timeout)
            return 0
        def poll(self):
            return None
        def terminate(self):
            self.terminated=True
        def kill(self):
            self.killed=True
    process=Owned()
    monkeypatch.setattr(launcher.subprocess,'Popen',lambda *args,**kwargs:process)
    assert launcher.run_command(['fixture-never-executed'])==130
    assert process.terminated and process.killed==needs_kill
