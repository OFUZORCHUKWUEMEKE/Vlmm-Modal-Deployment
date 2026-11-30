# Vlmm-Modal-Deployment

Deploy [`thinkingmachines/Inkling-2-Mini`](https://huggingface.co/thinkingmachines/Inkling-2-Mini) on [Modal](https://modal.com) using `vllm/vllm-openai:nightly` as an OpenAI-compatible API server, wired into the local `pi` coding agent.

## What's Inside

- [`vllm_serve.py`](./vllm_serve.py) — Modal app (`inkling-2-mini-vllm`) serving `thinkingmachines/Inkling-2-Mini` on port `8000` via `@modal.web_server` and `@modal.concurrent(max_inputs=16)`.
- [`DEPLOYMENT.md`](./DEPLOYMENT.md) — Detailed setup log, troubleshooting notes, and verification steps.

## Key Features

- **GPU & Scale-to-Zero**: Runs on a single `L40S` GPU (switchable to `H100` via `GPU_TYPE`), scaling to zero after 5 minutes (`scaledown_window=300`, `startup_timeout=600`).
- **256K Context Window**: Configured with `--max-model-len 262144` (model natively supports up to 1M tokens).
- **Tool Calling & Reasoning**: Enabled via `--enable-auto-tool-choice`, `--tool-call-parser inkling`, and `--reasoning-parser inkling`.
- **Accelerated Inference**: Uses **DSpark** speculative decoding (`num_speculative_tokens: 7`) and CUDA Graphs / `torch.compile`.
- **Persistent Volume Caches**: Mounts Modal Volumes at `/root/.cache/huggingface` and `/root/.cache/vllm` so weights and compiled kernels persist across cold starts.
- **Bearer Auth**: Protected with a Modal secret (`vllm-api-key` -> `VLLM_API_KEY`).

## Measured Performance (Single L40S)

Streaming 512 completion tokens (`40` prompt tokens) against the warm Modal endpoint:

- **Decode speed:** `128.65 tok/s` (`3.980 s` decode time)
- **Time to First Token (TTFT):** `1.480 s`
- **Overall throughput:** `93.77 tok/s` (`5.460 s` total)

## Quickstart

### 1. Create the Modal API Key Secret

```bash
modal secret create vllm-api-key VLLM_API_KEY="<your-secure-token>"
export MODAL_VLLM_KEY="<your-secure-token>"
```

### 2. Deploy to Modal

```bash
modal deploy vllm_serve.py
```

Verify the endpoint is live (use `-L` so `curl` follows Modal's `303` cold-start redirect):

```bash
curl -L -H "Authorization: Bearer $MODAL_VLLM_KEY" \
  https://<your-modal-app-url>.modal.run/v1/models
```

### 3. Configure `pi` (`~/.pi/agent/models.json`)

Add the `modal` provider (note that `pi` resolves env var names in `apiKey` without a `$` prefix):

```json
{
  "providers": {
    "modal": {
      "baseUrl": "https://<your-modal-app-url>.modal.run/v1",
      "api": "openai-completions",
      "apiKey": "MODAL_VLLM_KEY",
      "compat": {
        "supportsDeveloperRole": false
      },
      "models": [
        {
          "id": "thinkingmachines/Inkling-2-Mini",
          "contextWindow": 262144,
          "maxTokens": 8192
        }
      ]
    }
  }
}
```

Test it with `pi`:

```bash
pi --list-models modal
pi --provider modal --model thinkingmachines/Inkling-2-Mini -p "List the files in this directory."
```
