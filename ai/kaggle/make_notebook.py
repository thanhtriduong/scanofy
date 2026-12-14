"""Write scanofy_ocr_text8_gpu.ipynb from the cells below (keeps the notebook reviewable as plain Python).

Usage: python ai/kaggle/make_notebook.py
"""
import json
from pathlib import Path

CELLS = [
("md", """# Scanofy: so sánh 4 engine OCR trên 8 trang text smoke (GPU Kaggle)

Notebook chạy đúng harness `ai.evaluation` của dự án, trên cùng 8 trang và ground truth đã khóa (GT review v7).
Mỗi engine chạy một lượt, không chọn lại kết quả tốt nhất. Cuối notebook có file zip kết quả để tải về máy và chấm lại.

**Trước khi chạy:**
1. Tải `scanofy-ocr-text8.zip` (tạo bằng `ai/kaggle/pack.py`) lên Kaggle thành một *Dataset* riêng tư, rồi *Add Input* vào notebook này.
2. *Settings → Accelerator → GPU T4 x2*; *Settings → Internet → On* (cần tài khoản đã xác minh số điện thoại).
3. *Run All*. Cả lượt mất khoảng 40–70 phút, phần lớn là cài đặt và tải model.

| Engine | Cách chạy trên Kaggle | So với lượt CPU trên máy |
|---|---|---|
| PaddleOCR 3.3.2 | Không chạy (mặc định) | Dùng kết quả CPU trên máy |
| MinerU 4.2.3 | Không chạy (mặc định) | Dùng kết quả CPU trên máy |
| Vintern-1B-v3.5 | vLLM, fp16, GPU 0 | Cùng checkpoint, khác runtime |
| Chandra OCR 2 | vLLM, fp16, GPU 1 | **Checkpoint gốc**, không phải bản Q4 trên máy |
"""),
("code", """# Cấu hình. Đổi True/False để chạy lại riêng một engine.
import glob, json, os, shutil, subprocess, sys, time, urllib.request, zipfile, hashlib
from pathlib import Path

# MinerU và PaddleOCR đã có kết quả CPU trên máy (ai/evaluation_runs/pilot-text8-v2/mineru-paddle). Trên GPU Kaggle
# MinerU tự chuyển sang pipeline lai có VLM (khác lượt CPU) và lỗi lệch cuDNN, nên mặc định chỉ chạy hai model thị giác.
RUN = dict(mineru=False, paddleocr=False, vintern=True, chandra=True, chandra_q4=False)
VISION_MAX_TOKENS = 4096          # đủ cho một trang chữ; lượt CPU trước bị cắt ở 512–2048
TIMEOUT = 1800                    # giây cho mỗi trang/engine
WORK, OUT = Path("/kaggle/working/scanofy"), Path("/kaggle/working/out")
VLLM_ENV = Path("/kaggle/tmp/vllm-env")
MANIFEST = "ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v7-text-smoke.json"
LOCK = "ai/evaluation_runs/gt-protocol-v7-20261209/text8/ground-truth-lock.json"
subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.total", "--format=csv"])
print(sys.version)
"""),
("code", """# Lấy gói dữ liệu từ Input (zip hoặc thư mục Kaggle đã tự giải nén) và kiểm tra hash từng file.
found = glob.glob("/kaggle/input/**/scanofy-ocr-text8.zip", recursive=True) or glob.glob("/kaggle/input/**/scanofy/PACK.json", recursive=True)
assert found, "Chưa thêm dataset chứa scanofy-ocr-text8.zip vào Input."
if WORK.exists():
    shutil.rmtree(WORK)
if found[0].endswith(".zip"):
    with zipfile.ZipFile(found[0]) as z:
        z.extractall(WORK.parent)
else:
    shutil.copytree(Path(found[0]).parent, WORK)
pack = json.loads((WORK / "PACK.json").read_text())
bad = [p for p, h in pack["files"].items() if hashlib.sha256((WORK / p).read_bytes()).hexdigest() != h]
assert not bad, f"Sai hash: {bad[:5]}"
print(f"OK: {len(pack['files'])} file, đóng gói lúc {pack['created_utc']}")
"""),
("code", """# Môi trường chính: backend + MinerU + PaddleOCR (CPU, đúng phiên bản như trên máy).
def sh(cmd, **kw):
    print("$", cmd, flush=True)
    return subprocess.run(cmd, shell=True, check=True, **kw)

sh(f"pip install -q -r {WORK}/be/requirements.txt")
sh(f"pip install -q -r {WORK}/be/requirements-mineru.txt")
sh(f"pip install -q -r {WORK}/be/requirements-paddleocr.txt")
sh("mineru-kit --help > /dev/null && echo mineru-kit OK")
"""),
("code", """# vLLM trong môi trường riêng để không đụng torch của MinerU.
if RUN["vintern"] or RUN["chandra"]:
    sh("pip install -q uv")
    sh(f"uv venv -q {VLLM_ENV} --python 3.11 || uv venv -q {VLLM_ENV}")
    sh(f"uv pip install -q --python {VLLM_ENV}/bin/python vllm")
    sh(f"{VLLM_ENV}/bin/python -c 'import vllm; print(vllm.__version__)'")
"""),
("code", """# Kiểm tra dữ liệu và ground truth đúng bản đã khóa, trước khi chạy model.
os.chdir(WORK)
sh(f"python -m ai.evaluation validate --manifest {MANIFEST} --lock {LOCK} > /kaggle/working/validate.json && echo validate OK")
"""),
("code", """# Công cụ: chạy harness, bật/tắt server vLLM.
OUT.mkdir(parents=True, exist_ok=True)
BASE_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "VISION_MAX_TOKENS": str(VISION_MAX_TOKENS),
            "VISION_TIMEOUT_SECONDS": str(TIMEOUT), "MINERU_TIMEOUT_SECONDS": str(TIMEOUT),
            "PADDLEOCR_TIMEOUT_SECONDS": str(TIMEOUT)}

def run_eval(name, engines, **env):
    target = OUT / "runs" / name
    if target.exists():
        shutil.rmtree(target)
    cmd = ["python", "-m", "ai.evaluation", "run", "--manifest", MANIFEST, "--lock", LOCK, "--output", str(target),
           "--engines", *engines, "--paddle-deskew", "off", "--timeout", str(TIMEOUT)]
    code = subprocess.run(cmd, cwd=WORK, env={**BASE_ENV, **env}).returncode
    print(f"{name}: exit {code} (khác 0 nghĩa là có trang không hoàn tất; xem report.md)")

def start_server(model, name, port, gpu, max_len, extra=()):
    log = open(OUT / f"server-{name}.log", "w")
    cmd = [f"{VLLM_ENV}/bin/vllm", "serve", model, "--served-model-name", name, "--port", str(port),
           "--host", "127.0.0.1", "--dtype", "half", "--max-model-len", str(max_len),
           "--gpu-memory-utilization", "0.90", "--trust-remote-code", *extra]
    # Server còn sót từ lần bấm Interrupt trước sẽ giữ cổng và bộ nhớ GPU.
    subprocess.run(f"pkill -f 'served-model-name {name}'", shell=True)
    time.sleep(3)
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)})
    try:
        for _ in range(180):  # tải và nạp model có thể mất 10–15 phút
            if proc.poll() is not None:
                break
            try:
                models = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=5))
                print("server sẵn sàng:", [m["id"] for m in models["data"]])
                return proc
            except Exception:
                time.sleep(10)
    except BaseException:
        proc.kill()
        raise
    print(open(OUT / f"server-{name}.log").read()[-4000:])
    proc.kill()
    raise RuntimeError(f"Server {name} không lên được; log ở trên.")

def stop_server(proc):
    proc.terminate()
    try:
        proc.wait(60)
    except subprocess.TimeoutExpired:
        proc.kill()
"""),
("code", """# MinerU (GPU 0) và PaddleOCR (CPU).
engines = [e for e in ("mineru", "paddleocr") if RUN[e]]
if engines:
    run_eval("mineru-paddle", engines, CUDA_VISIBLE_DEVICES="0")
"""),
("code", """# Vintern-1B-v3.5 qua vLLM trên GPU 0.
if RUN["vintern"]:
    server = start_server("5CD-AI/Vintern-1B-v3_5", "vintern", 8012, gpu=0, max_len=8192)
    try:
        run_eval("vintern", ["vintern"], VINTERN_ENABLED="true", VINTERN_BASE_URL="http://127.0.0.1:8012/v1",
                 VINTERN_MODEL="vintern")
    finally:
        stop_server(server)
"""),
("code", """# Chandra OCR 2 (checkpoint gốc 5B) qua vLLM trên GPU 1.
# Nếu server báo thiếu bộ nhớ: giảm max_len xuống 12288; nếu T4 không chạy được kiến trúc này, ghi lại log và bỏ qua.
if RUN["chandra"]:
    server = start_server("datalab-to/chandra-ocr-2", "chandra", 8011, gpu=1, max_len=16384)
    try:
        run_eval("chandra", ["chandra"], CHANDRA_ENABLED="true", CHANDRA_BASE_URL="http://127.0.0.1:8011/v1",
                 CHANDRA_MODEL="chandra")
    finally:
        stop_server(server)
"""),
("code", """# Phương án B cho Chandra: đúng bản GGUF Q4_K_M đang chạy CPU trên máy (ai/serve/chandra-cpu.lock.json), qua llama.cpp
# b13077 build CUDA cho T4. Dùng khi vLLM không chạy được Chandra 2 trên T4. Build mất khoảng 10 phút.
CHANDRA_Q4 = dict(repo="prithivMLmods/chandra-ocr-2-GGUF", revision="abbe13142e5af96a4ebb65b609c510557c38d52f", files={
    "chandra-ocr-2.Q4_K_M.gguf": "bde0505fda04eb1a89e122b2112e60b10c8c9697db5ca90a2e03635984f3a07d",
    "chandra-ocr-2.mmproj-f16.gguf": "a270372d5d47a36be9fc8bd9b4ef1cd9333a4b2599b21ece9480934d055ae57f"})
if RUN.get("chandra_q4"):
    llama = Path("/kaggle/tmp/llama.cpp")
    if not (llama / "build/bin/llama-server").exists():
        sh(f"rm -rf {llama} && git clone -q --depth 1 --branch b13077 https://github.com/ggml-org/llama.cpp {llama}")
        # Kaggle: CMake không tự thấy libcuda, phải chỉ đường dẫn driver (hoặc stub) và nvcc.
        driver = (glob.glob("/usr/local/cuda*/lib64/stubs/libcuda.so") + glob.glob("/usr/local/cuda*/targets/x86_64-linux/lib/stubs/libcuda.so")
                  + glob.glob("/usr/lib/x86_64-linux-gnu/libcuda.so*") + glob.glob("/usr/local/nvidia/lib64/libcuda.so*"))
        assert driver, "Không thấy libcuda"
        nvcc = shutil.which("nvcc") or "/usr/local/cuda/bin/nvcc"
        sh(f"cmake -S {llama} -B {llama}/build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DLLAMA_CURL=OFF "
           f"-DCMAKE_CUDA_COMPILER={nvcc} -DCUDA_cuda_driver_LIBRARY={driver[0]} > /kaggle/tmp/llama-cmake.log 2>&1 "
           "|| (tail -30 /kaggle/tmp/llama-cmake.log; false)")
        sh(f"cmake --build {llama}/build --target llama-server -j 4 > /kaggle/tmp/llama-build.log 2>&1 || (tail -40 /kaggle/tmp/llama-build.log; false)")
    from huggingface_hub import hf_hub_download
    paths = {}
    for name, digest in CHANDRA_Q4["files"].items():
        paths[name] = hf_hub_download(CHANDRA_Q4["repo"], name, revision=CHANDRA_Q4["revision"])
        h = hashlib.sha256()
        with open(paths[name], "rb") as f:
            for block in iter(lambda: f.read(1 << 24), b""):
                h.update(block)
        assert h.hexdigest() == digest, f"Sai SHA-256: {name}"
    subprocess.run("pkill -f llama-server", shell=True)
    log = open(OUT / "server-chandra-q4.log", "w")
    proc = subprocess.Popen([str(llama / "build/bin/llama-server"), "-m", paths["chandra-ocr-2.Q4_K_M.gguf"],
        "--mmproj", paths["chandra-ocr-2.mmproj-f16.gguf"], "--n-gpu-layers", "99", "--ctx-size", "12288",
        "--parallel", "1", "--n-predict", str(VISION_MAX_TOKENS), "--image-min-tokens", "64", "--image-max-tokens", "2048",
        "--reasoning", "off", "--jinja", "--no-webui", "--alias", "chandra", "--host", "127.0.0.1", "--port", "8011",
        "--timeout", "600"], stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "CUDA_VISIBLE_DEVICES": "1"})
    try:
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError(open(OUT / "server-chandra-q4.log").read()[-3000:])
            try:
                print(json.load(urllib.request.urlopen("http://127.0.0.1:8011/v1/models", timeout=5))["data"][0]["id"], "sẵn sàng")
                break
            except Exception:
                time.sleep(10)
        run_eval("chandra-q4", ["chandra"], CHANDRA_ENABLED="true", CHANDRA_BASE_URL="http://127.0.0.1:8011/v1",
                 CHANDRA_MODEL="chandra")
    finally:
        proc.terminate()
"""),
("code", """# Gộp kết quả các engine đã bật, chấm trên cùng ground truth đã khóa (4 engine được gộp lại trên máy).
wanted = {"mineru-paddle": RUN["mineru"] or RUN["paddleocr"], "vintern": RUN["vintern"], "chandra": RUN["chandra"],
          "chandra-q4": RUN.get("chandra_q4")}
rows = []
for path in sorted(OUT / "runs" / name / "attempts.jsonl" for name, on in wanted.items() if on):
    if not path.exists():
        continue
    rows += [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
(OUT / "predictions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\\n" for r in rows))
from importlib.metadata import version, PackageNotFoundError
versions = {}
for name in ("mineru", "paddleocr", "paddlepaddle", "torch"):
    try:
        versions[name] = version(name)
    except PackageNotFoundError:
        versions[name] = None
if VLLM_ENV.exists():
    versions["vllm"] = subprocess.run([f"{VLLM_ENV}/bin/python", "-c", "import vllm; print(vllm.__version__)"],
                                      capture_output=True, text=True).stdout.strip()
gpus = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                      capture_output=True, text=True).stdout.strip().splitlines()
(OUT / "environment.json").write_text(json.dumps(dict(platform="kaggle", gpus=gpus, python=sys.version, versions=versions,
    vision_max_tokens=VISION_MAX_TOKENS, pack_created=pack["created_utc"], run=RUN), ensure_ascii=False, indent=1))
score = OUT / "score"
if score.exists():
    shutil.rmtree(score)
subprocess.run(["python", "-m", "ai.evaluation", "score", "--manifest", MANIFEST, "--lock", LOCK,
                "--predictions", str(OUT / "predictions.jsonl"), "--output", str(score)], cwd=WORK)
print((score / "report.md").read_text()[:6000])
"""),
("code", """# Đóng gói để tải về: Output → scanofy-kaggle-text8-results.zip
result = Path("/kaggle/working/scanofy-kaggle-text8-results")
shutil.make_archive(str(result), "zip", OUT)
print(result.with_suffix(".zip"), round(result.with_suffix(".zip").stat().st_size / 1e6, 1), "MB")
"""),
("md", """## Sau khi chạy xong

Tải `scanofy-kaggle-text8-results.zip` ở tab Output, giải nén vào `ai/evaluation_runs/kaggle-text8-gpu-v1/` trên máy,
rồi chấm lại bằng code trên máy (không gọi model) theo hướng dẫn trong `ai/kaggle/README.md`."""),
]


def main():
    cells = [{"cell_type": "markdown" if kind == "md" else "code", "metadata": {}, "source": text.strip("\n").splitlines(True),
              **({"execution_count": None, "outputs": []} if kind == "code" else {})} for kind, text in CELLS]
    notebook = {"cells": cells, "nbformat": 4, "nbformat_minor": 5, "metadata": {
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"},
        "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True}}}
    out = Path(__file__).with_name("scanofy_ocr_text8_gpu.ipynb")
    out.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
