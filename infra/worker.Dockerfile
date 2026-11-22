FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/api
WORKDIR /app
COPY services/worker/requirements.txt ./worker-requirements.txt
COPY services/api/requirements.txt ./api-requirements.txt
RUN pip install --no-cache-dir -r worker-requirements.txt -r api-requirements.txt
COPY services/worker/requirements-extraction.txt ./
RUN pip install --no-cache-dir -r requirements-extraction.txt
COPY services/api/app/ ./api/app/
COPY services/worker/*.py ./
USER 10001
CMD ["celery", "-A", "worker", "worker", "--loglevel=INFO", "--concurrency=2"]
