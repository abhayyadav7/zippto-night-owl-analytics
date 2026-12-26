ARG RUNTIME=installed
ARG WHEELS=scratch
FROM ${WHEELS} AS wheels
FROM python:3.12-slim AS installed
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ARG OPTIONAL=none
COPY requirements*.txt models.txt ./
RUN --mount=type=bind,from=wheels,target=/wheels set -eu; \
    useradd --uid 10001 --create-home analyst; \
    export PIP_FIND_LINKS=/wheels; \
    if ls /wheels/*.whl >/dev/null 2>&1; then export PIP_NO_INDEX=1; fi; \
    pip install --no-compile --no-cache-dir -r requirements.txt; \
    if [ "$OPTIONAL" = api ]; then pip install --no-compile --no-cache-dir -r requirements-api.txt; \
    elif [ "$OPTIONAL" = models ]; then pip install --no-compile --no-cache-dir -r models.txt; fi
RUN mkdir -p /app/private /app/.tmp && chown 10001:10001 /app/private /app/.tmp
FROM ${RUNTIME}
WORKDIR /app
COPY --chown=10001:10001 . .
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health',timeout=3)"
USER analyst
EXPOSE 8501
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.headless=true"]
