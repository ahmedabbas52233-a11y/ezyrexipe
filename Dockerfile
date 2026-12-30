FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY ezyrexipe ./ezyrexipe
COPY frontend ./frontend
RUN pip install . && useradd -m app
USER app
ENV EZYREXIPE_FRONTEND=/app/frontend PORT=8000
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/api/health'%os.environ.get('PORT','8000'))"
CMD ["sh", "-c", "python -m ezyrexipe --host 0.0.0.0 --port ${PORT}"]
