# Hugging Face Space (Docker SDK). The built index is downloaded at start-up
# from a private dataset repo: set the Space variable KISANSAAR_ARTIFACTS_REPO
# and the secret HF_TOKEN (read-only). PARAM2_API_URL / PARAM2_API_KEY are
# optional secrets: without them the app serves cached queries only.
FROM python:3.11-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user app ./app
COPY --chown=user web ./web
COPY --chown=user pipeline ./pipeline
RUN mkdir -p data vectors cache

EXPOSE 7860
CMD ["sh", "-c", "python -m pipeline.artifacts fetch && exec uvicorn app.main:app --host 0.0.0.0 --port 7860"]
