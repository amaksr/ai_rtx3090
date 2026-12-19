# The shopping list apps and their acceptance tests, without a model or a GPU.
# Used by compose.yaml in the repo root.

# app: one implementation, the folder DIR (it must hold app/main.py and static/)
FROM python:3.13-slim-bookworm AS app
RUN pip install --no-cache-dir fastapi==0.136.3 pydantic==2.13.4 uvicorn==0.49.0
RUN useradd --create-home app && mkdir /data && chown app /data
ARG DIR=reference/vanilla-en
WORKDIR /app
COPY ${DIR}/app app
COPY ${DIR}/static static
ENV SHOPPING_DB=/data/shopping.db PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# tests: the acceptance tests with Chromium; choose the app with --impl
FROM python:3.13-slim-bookworm AS tests
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright PYTHONDONTWRITEBYTECODE=1
# Playwright's Node.js needs libatomic1.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /repo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium
COPY stories/tests stories/tests
COPY reference reference
COPY apps apps
ENTRYPOINT ["pytest", "stories/tests", "-q", "-p", "no:cacheprovider"]
CMD ["--impl", "reference/vanilla-en"]
