FROM python:3.12-alpine

RUN apk upgrade --no-cache \
  && addgroup -S appgroup && adduser -S -G appgroup -u 10001 appuser

WORKDIR /app
COPY main.py /app/main.py
COPY static/ /app/static/

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz')" || exit 1

CMD ["python", "/app/main.py"]
