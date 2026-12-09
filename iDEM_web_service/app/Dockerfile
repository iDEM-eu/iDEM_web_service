FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# requirements.txt lives in app/
COPY app/requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt \
    && python -m spacy download en_core_web_sm \
    && python -m spacy download it_core_news_sm \
    && python -m spacy download es_core_news_sm \
    && python -m spacy download ca_core_news_sm

# Copy the whole project into /app
COPY . /app

EXPOSE 8000

ENV FLASK_APP=run.py \
    PYTHONUNBUFFERED=1

# Use python -m gunicorn to be robust
CMD ["python", "-m", "gunicorn", "-b", "0.0.0.0:8000", "--timeout", "300", "run:app"]

