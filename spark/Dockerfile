FROM apache/spark:3.5.1

USER root

# Install Python dependencies
RUN pip install --no-cache-dir \
    pymongo==4.8.0 \
    python-dotenv==1.0.1

# Set working directory
WORKDIR /opt/app

# Copy application code
COPY spark/stream_vitals.py /opt/app/stream_vitals.py

# Create checkpoint directory
RUN mkdir -p /tmp/icu-mvp-spark-checkpoints && \
    chmod -R 777 /tmp/icu-mvp-spark-checkpoints

# (Optional but recommended) ensure Spark can access python
ENV PYSPARK_PYTHON=python3
ENV PYSPARK_DRIVER_PYTHON=python3

# Switch back to Spark default user (usually root is fine unless you enforce security)
USER root

# Correct spark-submit path for Apache image
CMD ["/opt/spark/bin/spark-submit", \
     "--packages", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1", \
     "/opt/app/stream_vitals.py"]