FROM python:3.11-slim

WORKDIR /producer
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY producer/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY producer/ /producer
COPY app/icu_dashboard/seed.py /producer/seed.py

CMD ["python", "vitals_producer.py"]
