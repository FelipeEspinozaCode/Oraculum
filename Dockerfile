FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FORWARDED_ALLOW_IPS=""

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system oraculum \
    && useradd --system --gid oraculum --create-home oraculum

COPY --chown=oraculum:oraculum . .
RUN chown -R oraculum:oraculum /app

USER oraculum

EXPOSE 8000

# FORWARDED_ALLOW_IPS vacío desactiva la confianza en X-Forwarded-For.
# Si hay un reverse proxy confiable, definir FORWARDED_ALLOW_IPS con su IP.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
