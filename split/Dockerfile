FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y \
        libgl1 \
        libglib2.0-0 \
        libfontconfig1 \
        libfreetype6 \
        libsm6 \
        libxext6 \
        libxrender1 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /app
COPY src/ /app/
CMD ["python3", "main.py"]