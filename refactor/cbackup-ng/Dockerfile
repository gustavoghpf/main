FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependências primeiro (cache de camada)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Usuário não-root
RUN useradd --create-home --uid 10001 cbackup && chown -R cbackup /app
USER cbackup

EXPOSE 8000

# Em produção rode atrás de um proxy TLS (nginx/traefik).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
