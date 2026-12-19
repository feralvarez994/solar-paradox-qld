# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Bronze: raw price & demand
# MAGIC
# MAGIC **Goal:** load every raw AEMO CSV from the Volume into a Delta table, exactly as it came.
# MAGIC
# MAGIC **Why bronze keeps everything as text:** if AEMO changes a format, bronze still loads, and
# MAGIC the problem shows up in silver where we can handle it. Bronze is our replayable copy of the source.
# MAGIC
# MAGIC **Tool: Auto Loader (`cloudFiles`).** It remembers which files it has already processed
# MAGIC (in a checkpoint), so each run only ingests *new* files. With `trigger(availableNow=True)`
# MAGIC it processes what's pending and stops, which is ideal for a scheduled job.

# COMMAND ----------

from pyspark.sql import functions as F

CATALOG = "workspace"
SCHEMA = "solar_paradox"
BASE = f"/Volumes/{CATALOG}/{SCHEMA}/raw"

SOURCE_PATH = f"{BASE}/aemo/price_and_demand"
CHECKPOINT = f"{BASE}/_checkpoints/bronze_price_demand"
SCHEMA_LOCATION = f"{BASE}/_schemas/bronze_price_demand"
TARGET_TABLE = f"{CATALOG}.{SCHEMA}.bronze_price_demand"

# COMMAND ----------

raw_stream = (
    spark.readStream.format("cloudFiles")
    .option("cloudFiles.format", "csv")
    .option("cloudFiles.schemaLocation", SCHEMA_LOCATION)
    .option("cloudFiles.inferColumnTypes", "false")  # keep everything as string in bronze
    .option("header", "true")
    .load(SOURCE_PATH)
)

# Add lineage columns: which file each row came from and when we loaded it.
# The folder 'region=QLD1' is also read automatically as a 'region' partition column.
bronze = raw_stream.select(
    "*",
    F.col("_metadata.file_path").alias("_source_file"),
    F.current_timestamp().alias("_ingested_at"),
)

# COMMAND ----------

query = (
    bronze.writeStream.format("delta")
    .option("checkpointLocation", CHECKPOINT)
    .option("mergeSchema", "true")
    .trigger(availableNow=True)
    .toTable(TARGET_TABLE)
)
query.awaitTermination()

# COMMAND ----------

# MAGIC %md
# MAGIC ### Quick checks

# COMMAND ----------

display(
    spark.table(TARGET_TABLE)
    .groupBy("REGION")
    .agg(
        F.count("*").alias("rows"),
        F.countDistinct("_source_file").alias("files"),
        F.min("SETTLEMENTDATE").alias("first_interval"),
        F.max("SETTLEMENTDATE").alias("last_interval"),
    )
)
