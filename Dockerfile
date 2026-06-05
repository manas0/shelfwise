FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

ENV SHELFWISE_DB=/data/shelfwise.db
RUN mkdir -p /data
EXPOSE 8000
CMD ["shelfwise", "serve", "--db", "/data/shelfwise.db", "--host", "0.0.0.0", "--port", "8000"]
