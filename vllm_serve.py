"""Modal deployment for thinkingmachines/Inkling-2-Mini served via vLLM."""

import os
import subprocess

import modal

MODEL_NAME = "thinkingmachines/Inkling-2-Mini"
GPU_TYPE = "L40S"  # Switch to "H100" if needed
VLLM_PORT = 8000

vllm_image = (
    modal.Image.from_registry("vllm/vllm-openai:nightly")
    .entrypoint([])
    .run_commands(
        "ln -sf $(which python3) /usr/local/bin/python && "
        "(python3 -m pip install 'huggingface_hub[hf_transfer]' || uv pip install --system 'huggingface_hub[hf_transfer]')"
    )
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
)

hf_cache_vol = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
vllm_cache_vol = modal.Volume.from_name("vllm-cache", create_if_missing=True)

app = modal.App("inkling-2-mini-vllm")


@app.function(
    image=vllm_image,
    gpu=GPU_TYPE,
    scaledown_window=300,
    timeout=600,
    volumes={
        "/root/.cache/huggingface": hf_cache_vol,
        "/root/.cache/vllm": vllm_cache_vol,
    },
    secrets=[modal.Secret.from_name("vllm-api-key")],
)
@modal.concurrent(max_inputs=16)
@modal.web_server(port=VLLM_PORT, startup_timeout=600)
def serve():
    """Start the vLLM OpenAI-compatible server for Inkling-2-Mini."""
    api_key = os.environ["VLLM_API_KEY"]

    cmd = [
        "vllm",
        "serve",
        MODEL_NAME,
        "--host",
        "0.0.0.0",
        "--port",
        str(VLLM_PORT),
        "--api-key",
        api_key,
        "--max-model-len",
        "262144",
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        "inkling",
        "--reasoning-parser",
        "inkling",
        "--speculative-config",
        '{"method":"dspark","num_speculative_tokens":7,"draft_sample_method":"probabilistic"}',
    ]

    subprocess.Popen(cmd)

