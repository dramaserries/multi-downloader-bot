FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# avd ko PATH mein add karein
ENV PATH="/root/.local/bin:${PATH}"

# avd agent-setup chalayein
RUN avd agent-setup

COPY . .

CMD python bot.py
