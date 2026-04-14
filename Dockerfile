FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    wget gnupg curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    playwright \
    beautifulsoup4 \
    requests

RUN playwright install chromium && playwright install-deps chromium

COPY nintendo_ticket_checker.py .

CMD ["python", "nintendo_ticket_checker.py"]
