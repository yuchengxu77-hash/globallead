FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY services/api/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY services/worker/requirements-extraction.txt ./
COPY scrapling-templates/pyproject.toml scrapling-templates/README.md ./scrapling-templates/
COPY scrapling-templates/src/ ./scrapling-templates/src/
RUN pip install --no-cache-dir -r requirements-extraction.txt ./scrapling-templates
COPY scoring-engine/ ./scoring-engine/
RUN pip install --no-cache-dir ./scoring-engine
COPY services/api/ ./
COPY knowledge-base/ /app/knowledge-base/
USER 10001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
