FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 docsentry
COPY docsentry ./docsentry
COPY sample_repo ./sample_repo
USER docsentry
ENV PORT=8000 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh","-c","exec python -m uvicorn docsentry.web.server:app --host 0.0.0.0 --port \"$PORT\" --limit-concurrency 32"]
