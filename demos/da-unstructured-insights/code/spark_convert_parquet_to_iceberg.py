
from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("Register_Existing_Data").getOrCreate()


# List of your 6 files in the bucket
files = [
  "customer_sensitive_data",
  "global_customer_identity",
  "global_regions",
  "historical_flavor_conversion_training",
  "order_items",
  "orders"
]

# 1. CRITICAL: Create the namespace first
# This maps to the BigQuery dataset. You can replace the dataset (acai_dataset) to whatever you want. But make sure to reference the same in line 45. 
# In any case, it creates a namespace in the name of the catalog. So in your BigQuery editor, you will reference the object in the format: Namespace.Dataset.Table

spark.sql("CREATE NAMESPACE IF NOT EXISTS acai_dataset")

# Loop through and register each as an Iceberg table in BigLake
for file_name in files:
  print(f"Registering {file_name} to BigLake...")

   # 2. Read the raw parquet file
  df = spark.read.parquet(f"gs://forrester-demo-05-data/{file_name}.parquet")

   # 3. Write to the catalog.
  # Note: Use .tableProperty inside the writeTo chain correctly
  df.writeTo(f"acai_dataset.{file_name}")       .using("iceberg")       .tableProperty("write.format.default", "parquet")       .createOrReplace()


print("All tables registered successfully!")
