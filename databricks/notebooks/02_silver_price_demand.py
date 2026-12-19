# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Silver: clean, typed price & demand
# MAGIC
# MAGIC **Goal:** one trustworthy row per region and interval, with proper types and useful columns.
# MAGIC
# MAGIC What happens here:
# MAGIC 1. **Types:** text → timestamp / double.
# MAGIC 2. **Interval length:** the NEM moved from 30-minute to 5-minute settlement on 1 Oct 2021.
# MAGIC    `SETTLEMENTDATE` marks the *end* of each interval, so we derive the start and the length.
# MAGIC 3. **Duplicates:** AEMO re-publishes files (e.g. the current month every day). We keep the
# MAGIC    most recently ingested version of each interval.
# MAGIC 4. **Helper columns:** date, hour, negative-price flags. These feed the "duck curve" analysis.
# MAGIC 5. **Data quality checks:** stop the pipeline if something is clearly wrong.
# MAGIC
# MAGIC Time zone note: NEM market time is AEST (UTC+10) all year, with no daylight saving,
# MAGIC which matches Queensland local time. We keep timestamps in market time.

# COMMAND ----------

from pyspark.sql import Window
from pyspark.sql import functions as F

CATALOG = "workspace"
SCHEMA = "solar_paradox"
SOURCE_TABLE = f"{CATALOG}.{SCHEMA}.bronze_price_demand"
TARGET_TABLE = f"{CATALOG}.{SCHEMA}.silver_price_demand"

FIVE_MINUTE_SETTLEMENT_START = "2021-10-01 00:05:00"
MARKET_FLOOR = -1000.0  # AUD/MWh, the lowest price the market allows

# COMMAND ----------

bronze = spark.table(SOURCE_TABLE)

typed = bronze.select(
    F.col("REGION").alias("region"),
    F.to_timestamp("SETTLEMENTDATE", "yyyy/MM/dd HH:mm:ss").alias("interval_end"),
    F.col("TOTALDEMAND").cast("double").alias("demand_mw"),
    F.col("RRP").cast("double").alias("price_aud_mwh"),
    F.col("PERIODTYPE").alias("period_type"),
    "_source_file",
    "_ingested_at",
)

# COMMAND ----------

# Keep the latest ingested copy of each (region, interval).
latest_first = Window.partitionBy("region", "interval_end").orderBy(F.col("_ingested_at").desc())
deduped = (
    typed.withColumn("_rank", F.row_number().over(latest_first))
    .filter("_rank = 1")
    .drop("_rank")
)

# COMMAND ----------

interval_minutes = F.when(
    F.col("interval_end") >= F.lit(FIVE_MINUTE_SETTLEMENT_START).cast("timestamp"), F.lit(5)
).otherwise(F.lit(30))

silver = (
    deduped.withColumn("interval_minutes", interval_minutes)
    .withColumn("interval_start", F.expr("interval_end - make_interval(0, 0, 0, 0, 0, interval_minutes, 0)"))
    .withColumn("trading_date", F.to_date("interval_start"))
    .withColumn("hour_of_day", F.hour("interval_start"))
    .withColumn("is_negative_price", F.col("price_aud_mwh") < 0)
    .withColumn("is_zero_or_negative_price", F.col("price_aud_mwh") <= 0)
    # Energy in MWh during the interval: MW × hours. Needed later for volume-weighted prices.
    .withColumn("energy_mwh", F.col("demand_mw") * F.col("interval_minutes") / 60)
    .select(
        "region", "interval_start", "interval_end", "interval_minutes", "trading_date",
        "hour_of_day", "demand_mw", "energy_mwh", "price_aud_mwh", "is_negative_price",
        "is_zero_or_negative_price", "period_type", "_source_file", "_ingested_at",
    )
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### Data quality checks
# MAGIC If any check fails the notebook raises an error, so a scheduled job stops instead of
# MAGIC publishing bad data downstream.

# COMMAND ----------

checks = silver.agg(
    F.sum(F.col("interval_end").isNull().cast("int")).alias("null_timestamps"),
    F.sum(F.col("price_aud_mwh").isNull().cast("int")).alias("null_prices"),
    F.sum((F.col("price_aud_mwh") < MARKET_FLOOR).cast("int")).alias("below_floor"),
    F.sum((F.col("demand_mw") < 0).cast("int")).alias("negative_demand"),
).first().asDict()

print(checks)
failed = {name: value for name, value in checks.items() if value and value > 0}
if failed:
    raise ValueError(f"Data quality checks failed: {failed}")

# COMMAND ----------

(
    silver.write.format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .partitionBy("region")
    .saveAsTable(TARGET_TABLE)
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### First look: how often is power free (or paid to use) in Queensland?

# COMMAND ----------

display(
    spark.table(TARGET_TABLE)
    .filter("region = 'QLD1'")
    .groupBy(F.year("trading_date").alias("year"))
    .agg(
        F.round(F.avg("price_aud_mwh"), 2).alias("avg_price"),
        F.round(100 * F.avg(F.col("is_zero_or_negative_price").cast("int")), 1).alias("pct_intervals_zero_or_negative"),
        F.min("price_aud_mwh").alias("min_price"),
        F.max("price_aud_mwh").alias("max_price"),
    )
    .orderBy("year")
)
