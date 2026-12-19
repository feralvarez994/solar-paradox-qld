# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Setup
# MAGIC Creates the schema and the Volume where raw AEMO files will land.
# MAGIC
# MAGIC Unity Catalog uses a three-level namespace: `catalog.schema.object`.
# MAGIC Databricks Free Edition gives you a catalog called `workspace`, so everything lives under
# MAGIC `workspace.solar_paradox`.
# MAGIC
# MAGIC Run this once.

# COMMAND ----------

CATALOG = "workspace"
SCHEMA = "solar_paradox"
VOLUME = "raw"

# COMMAND ----------

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA} COMMENT 'Solar Paradox QLD portfolio project'")

# A Volume is governed file storage inside Unity Catalog: the landing zone for raw files.
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.{VOLUME} COMMENT 'Raw files as downloaded from source'")

# COMMAND ----------

# Folder layout inside the Volume. Auto Loader also needs a place to keep its
# checkpoints and inferred schemas, so we create that too.
base = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}"
for folder in ["aemo/price_and_demand", "_checkpoints", "_schemas"]:
    dbutils.fs.mkdirs(f"{base}/{folder}")

display(dbutils.fs.ls(base))
