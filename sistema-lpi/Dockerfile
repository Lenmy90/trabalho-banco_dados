# Imagem oficial leve do Python 3.12
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    WAIT_FOR_DB=true

WORKDIR /app

# Instala dependências Python primeiro para melhor aproveitamento do cache de camadas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código-fonte e scripts auxiliares
COPY app ./app
COPY sql ./sql
COPY scripts ./scripts

# Usuário não privilegiado para execução mais segura
RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "app.main:create_wsgi_app()"]
