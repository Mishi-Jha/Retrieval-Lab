# Backend image for Hugging Face Spaces (Docker SDK); also runs on any Docker host.
FROM python:3.12-slim

# Spaces run the container as user 1000, so everything the app writes must belong to that user.
RUN useradd --create-home --uid 1000 user
USER user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RL_DATA_DIR=/home/user/app/data \
    RL_TORCH_THREADS=2 \
    PORT=7860

WORKDIR /home/user/app

# CPU-only PyTorch first: the default wheel bundles CUDA and is several GB larger.
COPY --chown=user requirements.txt .
RUN pip install --user torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --user -r requirements.txt

# Bake the embedding models into the image so the first index build does not download them.
RUN python -c "from sentence_transformers import SentenceTransformer as S; \
[S(m) for m in ('all-MiniLM-L6-v2', 'multi-qa-MiniLM-L6-cos-v1', 'BAAI/bge-small-en-v1.5')]"
# The models are in the image now; skip Hub update checks when they load.
ENV HF_HUB_OFFLINE=1

COPY --chown=user . .

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
