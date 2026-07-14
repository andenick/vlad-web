# Leonid — Soviet Statistical Corpus, public overview. FastAPI + Plotly, stock-only stack.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Deps. carson-telemetry (first-party analytics) is OPTIONAL and not bundled in
# this public repo; the app attaches it only if it is importable at runtime. We
# strip it from the requirements install here so the image builds standalone.
COPY app/requirements.txt /app/requirements.txt
RUN grep -v '^carson-telemetry' /app/requirements.txt > /tmp/req.txt && \
    pip install --no-cache-dir -r /tmp/req.txt

COPY app /app/app

EXPOSE 8090
CMD ["gunicorn", "app.main:app", \
     "-k", "uvicorn.workers.UvicornWorker", "-w", "2", \
     "-b", "0.0.0.0:8090", "--timeout", "120"]
