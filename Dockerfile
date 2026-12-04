FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN addgroup --system rda && adduser --system --ingroup rda rda

COPY requirements.txt ./
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt

COPY --chown=rda:rda backend ./backend
COPY --chown=rda:rda frontend ./frontend
COPY --chown=rda:rda assets ./assets
COPY --chown=rda:rda templates ./templates
COPY --chown=rda:rda logo.png ./logo.png

RUN mkdir -p /app/output/reportes /app/logs && chown -R rda:rda /app/output /app/logs

USER rda

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
