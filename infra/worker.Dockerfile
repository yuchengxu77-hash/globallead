FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/api
WORKDIR /app
COPY services/worker/requirements.txt ./worker-requirements.txt
COPY services/api/requirements.txt ./api-requirements.txt
RUN pip install --no-cache-dir -r worker-requirements.txt -r api-requirements.txt
COPY services/worker/requirements-extraction.txt ./
RUN pip install --no-cache-dir -r requirements-extraction.txt
COPY scrapling-templates/pyproject.toml scrapling-templates/README.md ./scrapling-templates/
COPY scrapling-templates/src/ ./scrapling-templates/src/
RUN pip install --no-cache-dir ./scrapling-templates
COPY scoring-engine/ ./scoring-engine/
RUN pip install --no-cache-dir ./scoring-engine
COPY services/api/app/ ./api/app/
COPY services/api/acquisition_celery.py ./
COPY services/worker/*.py ./
COPY licenses/Scrapling-BSD-3-Clause.txt /usr/share/doc/globallead/
COPY services/fetch/contract.py services/fetch/channel.py services/fetch/gateway_rpc.py ./
USER 10001
CMD ["celery", "-A", "worker", "worker", "--loglevel=INFO", "--concurrency=2"]
