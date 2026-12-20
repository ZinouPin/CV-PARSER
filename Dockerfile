FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    HOST=0.0.0.0

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Set ADMIN_TOKEN at runtime, e.g. docker run -e ADMIN_TOKEN=secret -p 8000:8000 ...
CMD ["sh", "-c", "exec python -m uvicorn main:application --host ${HOST:-0.0.0.0} --port ${PORT:-8000}"]
