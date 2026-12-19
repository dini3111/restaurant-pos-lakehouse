import argparse
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def argparse_args():
    parser = argparse.ArgumentParser(description="Ingest data into the Bronze layer of the Lakehouse.")
    parser.add_argument("--catalog", type=str, required=True, help="catalog.")
    parser.add_argument("--env", type=str, required=True, help="environment.")
    return parser.parse_args()



def autoloader_ingestion(spark,catalog,env,entity):

    df_read=(
        
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("cloudFiles.schemaLocation", f"/Volumes/{catalog}/{env}_bronze/raw_pos_files/{entity}_schemas")
        .option("cloudFiles.inferColumnTypes", "true")
        .option("header", "true")
        .option("cloudFiles.schemaEvolutionMode", "addNewColumns")
        .load(f"/Volumes/{catalog}/{env}_bronze/raw_pos_files/{entity}")
    
    )

    df_read_ready=df_read.withColumn("ingestion_timestamp",F.current_timestamp()).withColumn("filename",F.col("_metadata.file_path"))


    (
        df_read_ready.writeStream.format("delta")
        .outputMode("append")
        .option("mergeSchema", "true")
        .option("checkpointLocation", f"/Volumes/{catalog}/{env}_bronze/raw_pos_files/{entity}_checkpoints")
        .trigger(availableNow=True)
        .toTable(f"{catalog}.{env}_bronze.{entity}")
        .awaitTermination()
        
    )
        
    



def main():

    spark=SparkSession.builder.appName("Bronze Layer Ingestion").getOrCreate()
    args=argparse_args()
    entity_list=['stores','menu_items','pos_checks','pos_check_items']

    for entity in entity_list:
        try:
            autoloader_ingestion(spark,args.catalog, args.env, entity)
        except Exception as e:
            raise e

    

if __name__ == "__main__":
    main()