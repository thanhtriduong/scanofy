"""Loopback-only, single-inference Vintern CPU service using pinned local weights."""
from vintern_cpu_bootstrap import MODEL_DIR, MODEL_ID, REVISION, activate
activate()

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
from threading import Lock
import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from vintern_cpu_processing import decode_image, pixel_values


class Runtime:
    def __init__(self):
        self.model = self.tokenizer = None
        self.lock = Lock()
        self.max_tokens = int(os.environ.get("VINTERN_CPU_MAX_TOKENS", "512"))
        self.max_patches = int(os.environ.get("VINTERN_CPU_MAX_PATCHES", "2"))
        self.timeout = int(os.environ.get("VINTERN_CPU_TIMEOUT_SECONDS", "300"))

    def load(self):
        import torch
        from transformers import AutoModel, AutoTokenizer
        if not (MODEL_DIR / "scanofy-model.json").is_file():
            raise RuntimeError("Run ai/serve/download_vintern_cpu.py first.")
        if not 1 <= self.max_patches <= 4 or not 16 <= self.max_tokens <= 2048 or self.timeout < 1:
            raise ValueError("Invalid CPU runtime limits.")
        torch.set_num_threads(int(os.environ.get("VINTERN_CPU_THREADS", "4")))
        torch.set_num_interop_threads(1)
        print(f"Loading Vintern CPU float32, revision={REVISION}", flush=True)
        self.model = AutoModel.from_pretrained(str(MODEL_DIR), torch_dtype=torch.float32,
            low_cpu_mem_usage=True, trust_remote_code=True, local_files_only=True, use_flash_attn=False).eval().to("cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), trust_remote_code=True,
                                                       use_fast=False, local_files_only=True)
        print("Vintern CPU ready", flush=True)

    def generate(self, image, prompt, requested_tokens):
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList
        limit = min(requested_tokens, self.max_tokens)
        deadline = time.monotonic() + self.timeout
        class Budget(StoppingCriteria):
            steps, timed_out, last_token = 0, False, None
            def __call__(self, input_ids, scores, **kwargs):
                self.steps += 1
                self.last_token = int(input_ids[0, -1])
                self.timed_out = time.monotonic() >= deadline
                return self.timed_out
        budget = Budget()
        with torch.inference_mode():
            values = pixel_values(image, self.max_patches)
            if time.monotonic() >= deadline:
                raise TimeoutError("CPU image encoding exceeded time budget.")
            text = self.model.chat(self.tokenizer, values, "<image>\n" + prompt, {
                "max_new_tokens": limit, "do_sample": False, "num_beams": 1,
                "stopping_criteria": StoppingCriteriaList([budget]),
            }, history=None, return_history=False)
        if budget.timed_out:
            raise TimeoutError("CPU generation exceeded time budget.")
        eos = self.tokenizer.convert_tokens_to_ids(self.model.conv_template.sep.strip())
        finish = "length" if budget.steps >= limit and budget.last_token != eos else "stop"
        return text, finish, budget.steps, len(values)


runtime = Runtime()


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(runtime.load)
    yield


app = FastAPI(title="Scanofy Vintern CPU", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ready", "device": "cpu", "model": MODEL_ID, "revision": REVISION,
            "max_tokens": runtime.max_tokens, "max_patches": runtime.max_patches}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "vintern", "object": "model", "owned_by": "local"}]}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 24 * 1024 * 1024:
            raise HTTPException(413, "Request exceeds 24 MiB.")
    try:
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError("Chat body must be an object.")
        if data.get("model") not in {"vintern", MODEL_ID}:
            raise HTTPException(404, "Unknown model.")
        if data.get("stream"):
            raise HTTPException(400, "Streaming is not supported.")
        messages = data["messages"]
        if not isinstance(messages, list) or len(messages) != 1 or not isinstance(messages[0], dict) or messages[0]["role"] != "user":
            raise ValueError("One user message is required.")
        content = messages[0]["content"]
        if not isinstance(content, list) or any(not isinstance(part, dict) for part in content):
            raise ValueError("Message content must contain image/text parts.")
        images = [part["image_url"]["url"] for part in content if part.get("type") == "image_url"]
        texts = [part["text"] for part in content if part.get("type") == "text"]
        if len(images) != 1 or not texts or any(not isinstance(text, str) for text in texts):
            raise ValueError("One image and a text prompt are required.")
        prompt = "\n".join(texts)
        if len(prompt) > 8000:
            raise ValueError("Prompt exceeds length limit.")
        tokens = data.get("max_tokens", runtime.max_tokens)
        if type(tokens) is not int or tokens < 1:
            raise ValueError("max_tokens must be a positive integer.")
        image = decode_image(images[0])
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
        raise HTTPException(400, "Invalid image/chat request.") from exc
    if not runtime.lock.acquire(blocking=False):
        raise HTTPException(429, "Vintern CPU is busy; retry after the current page.")
    started = time.monotonic()
    try:
        # A client disconnect must not release the lock while native inference still runs.
        task = asyncio.create_task(asyncio.to_thread(runtime.generate, image, prompt, tokens))
        try:
            text, finish, count, patches = await asyncio.shield(task)
        except asyncio.CancelledError:
            try:
                await task
            finally:
                raise
    except TimeoutError as exc:
        raise HTTPException(504, "CPU inference exceeded its time budget.") from exc
    except Exception as exc:
        logging.getLogger("vintern_cpu").exception("CPU inference failed")
        raise HTTPException(500, "CPU inference failed; inspect local service logs.") from exc
    finally:
        runtime.lock.release()
    return {"id": f"chatcmpl-{uuid4()}", "object": "chat.completion", "model": "vintern",
            "choices": [{"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": text}}],
            "usage": {"completion_tokens": count}, "scanofy": {"device": "cpu", "revision": REVISION,
                "patches": patches, "elapsed_seconds": round(time.monotonic() - started, 3)}}
