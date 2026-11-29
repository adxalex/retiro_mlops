FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.py .
COPY src/ src/
COPY data/ data/
COPY scripts/ scripts/
COPY api.py .
COPY asgi.py .
COPY security.py .
COPY schemas.py .

ENV PORT=8000
ENV CHROMA_DIR=chroma
EXPOSE 8000

CMD ["sh", "-c", "if [ ! -f \"$CHROMA_DIR/chroma.sqlite3\" ]; then echo '[STARTUP] Descargando índice Chroma...'; python -m scripts.download_index || exit 1; fi; echo '[STARTUP] ChromaDB preparada'; exec python -m uvicorn asgi:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]