import os
from datetime import datetime, timezone

from pymongo import MongoClient
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, current_timestamp, from_json, lit, to_timestamp, when
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType

APP_NAME = os.getenv("SPARK_APP_NAME", "ICUClinicalStreaming")
KAFKA_BOOTSTRAP_SERVERS = os.getenv("SPARK_KAFKA_BOOTSTRAP_SERVERS", os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "patient-vitals-raw")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "icu_mvp")
CHECKPOINT = os.getenv("SPARK_CHECKPOINT", "/tmp/icu-mvp-spark-checkpoints")

schema = StructType([
    StructField("patient_id", StringType(), False),
    StructField("timestamp", StringType(), False),
    StructField("heart_rate", IntegerType(), True),
    StructField("spo2", IntegerType(), True),
    StructField("systolic_bp", IntegerType(), True),
    StructField("diastolic_bp", IntegerType(), True),
    StructField("temperature_c", DoubleType(), True),
    StructField("respiratory_rate", IntegerType(), True),
    StructField("glucose_mg_dl", IntegerType(), True),
    StructField("source", StringType(), True),
])


def risk_expr():
    return (
        when((col("heart_rate") > 130) | (col("heart_rate") < 45), 2).otherwise(0)
        + when(col("spo2") < 90, 3).when(col("spo2") < 94, 1).otherwise(0)
        + when((col("systolic_bp") < 90) | (col("systolic_bp") > 180), 2).otherwise(0)
        + when((col("temperature_c") > 39.0) | (col("temperature_c") < 35.5), 2).otherwise(0)
        + when((col("respiratory_rate") > 30) | (col("respiratory_rate") < 8), 2).when(col("respiratory_rate") > 24, 1).otherwise(0)
        + when((col("glucose_mg_dl") < 70) | (col("glucose_mg_dl") > 250), 1).otherwise(0)
    )


def write_batch(batch_df, batch_id):
    rows = [row.asDict(recursive=True) for row in batch_df.collect()]
    if not rows:
        return
    client = MongoClient(MONGO_URI)
    db = client[MONGO_DB]
    vitals = []
    alerts = []
    now = datetime.now(timezone.utc)
    for row in rows:
        row["batch_id"] = batch_id
        row["processed_at"] = now
        vitals.append(row)
        if row.get("risk_score", 0) >= 3:
            level = "CRITICAL" if row.get("risk_score", 0) >= 6 else "WATCH"
            alerts.append({
                "patient_id": row["patient_id"],
                "level": level,
                "status": "ACTIVE",
                "risk_score": row.get("risk_score"),
                "message": f"{level} risk score {row.get('risk_score')} from live vitals.",
                "vitals_snapshot": row,
                "created_at": now,
            })
    if vitals:
        db.vitals.insert_many(vitals)
    if alerts:
        db.alerts.insert_many(alerts)
    client.close()
    print(f"batch={batch_id} vitals={len(vitals)} alerts={len(alerts)}", flush=True)


def main():
    spark = (
        SparkSession.builder.appName(APP_NAME)
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS)
        .option("subscribe", KAFKA_TOPIC)
        .option("startingOffsets", "latest")
        .load()
    )
    parsed = raw.select(from_json(col("value").cast("string"), schema).alias("data")).select("data.*")
    scored = (
        parsed.withColumn("event_ts", to_timestamp(col("timestamp")))
        .withColumn("ingested_at", current_timestamp())
        .withColumn("risk_score", risk_expr())
        .withColumn("status", when(col("risk_score") >= 6, lit("CRITICAL")).when(col("risk_score") >= 3, lit("WATCH")).otherwise(lit("STABLE")))
    )
    query = (
        scored.writeStream.foreachBatch(write_batch)
        .outputMode("append")
        .option("checkpointLocation", CHECKPOINT)
        .trigger(processingTime="5 seconds")
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
