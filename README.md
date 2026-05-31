# Kaggle KoboldCpp VLM Runner

Kaggle runner for KoboldCpp + GGUF + mmproj vision models.

This repo was designed after testing Gemma 4 vision on Kaggle dual T4. KoboldCpp was more stable for Gemma 4 VLM than plain `llama-server` in this setup.

## What it does

- Downloads the latest `koboldcpp-linux-x64` binary.
- Downloads model GGUF and optional mmproj GGUF with aria2 + tqdm.
- Starts KoboldCpp in background.
- Shows a compact startup progress bar instead of long scrolling logs.
- Tests local KoboldCpp WebUI and OpenAI-compatible endpoints.
- Starts Cloudflare Tunnel by default, with ngrok fallback.

## Notebook

Use `notebooks/kaggle_koboldcpp_runner.ipynb`.

Cells:
1. Setup repo and download KoboldCpp.
2. Download model GGUF + mmproj.
3. Configure runtime.
4. Start KoboldCpp and wait for readiness.
5. Test local API.
6. Start Cloudflare Tunnel.
7. Optional ngrok fallback.
8. Optional status/cleanup.

## App config

```text
Base URL = https://TUNNEL_URL/v1
Chat URL = https://TUNNEL_URL/v1/chat/completions
Models URL = https://TUNNEL_URL/v1/models
API Key = local
Model = local
```

## Profiles

`stable` prioritizes stable image handling. It uses `--mmprojcpu`, context 2048, and batch 128.

`speed` is more aggressive and uses higher batch, flash attention, `--nommap`, and `--gpulayers 999`. Test it only after stable works.

Cloudflare Quick Tunnel is intended for testing/development. Use a named Cloudflare tunnel for permanent production.
