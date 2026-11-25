FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/fetch
WORKDIR /opt/fetch
COPY services/worker/secure_fetch.py services/worker/site_access.py ./
COPY services/worker/fixture_html.py ./
COPY services/fetch/*.py ./
USER 10002:10002
ENTRYPOINT ["python", "-m", "fetch_worker"]

