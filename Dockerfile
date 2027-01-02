FROM python:3.15-slim-bookworm AS deps
WORKDIR /build
COPY requirements.txt .
RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes --target=/packages -r requirements.txt

FROM python:3.15-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/packages
WORKDIR /app
COPY --from=deps /packages /packages
COPY server.py stream.py accounts.py model.json login.html dashboard.html ./
COPY data/review.db ./data/review.db
RUN mkdir -p /app/private && chown 10001:10001 /app/private && chmod 700 /app/private
USER 10001:10001
VOLUME ["/app/private"]
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s --retries=5 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz',timeout=3).read()"]
CMD ["python","server.py","--container"]
