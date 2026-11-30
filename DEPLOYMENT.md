# Deploying `thinkingmachines/Inkling-2-Mini` on Modal with vLLM & `pi`

This document explains everything that was set up, deployed, debugged, and verified to serve `thinkingmachines/Inkling-2-Mini` on Modal via vLLM and connect it to the local `pi` coding agent.

---

## 1. Environment Checks

1. **Modal CLI & Auth**: Verified `modal` (`1.6.4`) was installed and authenticated via `modal profile current` (`chukwuemekeofuzor`).
2. **Local `pi` CLI**: Verified `pi` (`0.66.0`) is installed via `nvm` (`/home/chukwuemek/.nvm/versions/node/v24.4.1/bin/pi`), which requires Node.js 20+ (loaded in `~/.bashrc` via `nvm.sh`).
3. **Existing `pi` Config**: Inspected `~/.pi/agent/models.json` to preserve the existing `nvidia` provider configuration.

---

## 2. Modal Deployment (`vllm_serve.py`)

Created [`vllm_serve.py`](./vllm_serve.py) with the following configuration:

- **Base Image**: `modal.Image.from_registry("vllm/vllm-openai:nightly")`
  - Cleared the default Docker entrypoint with `.entrypoint([])`.
  - Installed `huggingface_hub[hf_transfer]` and set `HF_HUB_ENABLE_HF_TRANSFER=1` for faster model downloads.
  - **Fix applied**: The `vllm/vllm-openai:nightly` image provides `python3` rather than `python`, which caused Modal's default `.pip_install(...)` (`python -m pip ...`) to fail with exit code `127`. Replaced it with `.run_commands(...)` to symlink `python3` to `/usr/local/bin/python` and install `huggingface_hub[hf_transfer]` via `python3 -m pip install` (with `uv pip install --system` fallback).
- **GPU & Scaling**:
  - `GPU_TYPE = "L40S"` (easy to switch to `"H100"` at the top of `vllm_serve.py`).
  - `scaledown_window=300` (5-minute scale-to-zero idle timeout) and `timeout=600`.
- **Persistent Caches**:
  - `huggingface-cache` Modal Volume mounted at `/root/.cache/huggingface`.
  - `vllm-cache` Modal Volume mounted at `/root/.cache/vllm`.
- **Authentication**:
  - Attached Modal secret `vllm-api-key` and read `os.environ["VLLM_API_KEY"]` to pass to `--api-key`.
- **Web Server & vLLM Flags**:
  - Decorated `serve()` with `@modal.concurrent(max_inputs=16)` and `@modal.web_server(port=8000, startup_timeout=600)`.
  - Launched `vllm serve thinkingmachines/Inkling-2-Mini` via `subprocess.Popen` with:
    - `--host 0.0.0.0`
    - `--port 8000`
    - `--api-key <VLLM_API_KEY>`
    - `--max-model-len 65536`
    - `--enable-auto-tool-choice`
    - `--tool-call-parser inkling`
    - `--reasoning-parser inkling`
    - `--enforce-eager`

---

## 3. Secret Creation, Deployment & Endpoint Verification

1. **API Key Secret**:
   - Generated a random URL-safe token with Python's `secrets.token_urlsafe(32)`.
   - Created the Modal secret `vllm-api-key` with key `VLLM_API_KEY`.
   - Exported `MODAL_VLLM_KEY` in `~/.bashrc`.
2. **Modal Deploy**:
   - Ran `modal deploy vllm_serve.py`.
   - Live endpoint deployed at:
     `https://chukwuemekeofuzor--inkling-2-mini-vllm-serve.us-east.modal.run`
3. **Endpoint Health Check**:
   - Verified `GET /v1/models` with `Authorization: Bearer $MODAL_VLLM_KEY`.
   - **Note**: During cold start, Modal's `@modal.web_server` proxy returns `HTTP 303` polling redirects until the container finishes loading the model. Using `curl -L` followed the redirect and returned `HTTP 200` with `thinkingmachines/Inkling-2-Mini` (`max_model_len: 65536`).

---

## 4. Local `pi` Harness Configuration

Updated `~/.pi/agent/models.json` (preserving the existing `nvidia` provider) to add the `modal` provider:

```json
"modal": {
  "baseUrl": "https://chukwuemekeofuzor--inkling-2-mini-vllm-serve.us-east.modal.run/v1",
  "api": "openai-completions",
  "apiKey": "MODAL_VLLM_KEY",
  "compat": {
    "supportsDeveloperRole": false
  },
  "models": [
    {
      "id": "thinkingmachines/Inkling-2-Mini",
      "contextWindow": 65536,
      "maxTokens": 8192
    }
  ]
}
```

- **Fix applied**: An initial test with `"apiKey": "$MODAL_VLLM_KEY"` returned `401 "Unauthorized"`. Inspecting `pi`'s `resolveConfigValueUncached` implementation showed that `pi` looks up `process.env[config]` directly without stripping a `$` prefix (falling back to the literal string `"$MODAL_VLLM_KEY"` when not found). Changing `apiKey` to `"MODAL_VLLM_KEY"` resolved the environment variable properly.

---

## 5. End-to-End Verification

1. **Model Discovery**:
   ```bash
   pi --list-models modal
   ```
   Confirmed `modal  thinkingmachines/Inkling-2-Mini  65.5K  8.2K` was listed.
2. **Tool-Calling Test**:
   ```bash
   pi --provider modal --model thinkingmachines/Inkling-2-Mini -p "List the files in this directory."
   ```
   Confirmed tool execution succeeded cleanly and listed the workspace files (`vllm_serve.py` and `__pycache__/vllm_serve.cpython-311.pyc`).

