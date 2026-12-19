---
title: Retrieval Lab API
emoji: 🔎
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Retrieval Lab: backend

The FastAPI backend of [Retrieval Lab](../README.md). The header above configures a
[Hugging Face Space](https://huggingface.co/docs/hub/spaces-sdks-docker) that runs this folder's
`Dockerfile`.

Run it locally with Docker:

```bash
docker build -t retrieval-lab-api .
docker run -p 7860:7860 -e RL_CORS_ORIGINS=http://localhost:5173 retrieval-lab-api
```

Then open http://localhost:7860/docs for the interactive API documentation.
