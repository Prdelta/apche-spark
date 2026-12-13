from pyspark.sql import SparkSession
from pyspark.sql.functions import avg, count, max as spark_max, min as spark_min, col, when

spark = (SparkSession.builder.appName("Laboratorio_Windows_50")
    .master("spark://192.168.1.10:7077")
    .config("spark.driver.host", "192.168.1.10")
    .config("spark.driver.bindAddress", "0.0.0.0")
    .config("spark.driver.port", "5001")
    .config("spark.blockManager.port", "5002")
    .config("spark.cores.max", "2")
    .config("spark.executor.memory", "1g")
    .getOrCreate())

# Archivo local en PC 1: se distribuye a los ejecutores mediante SparkFiles
spark.sparkContext.addFile(r"C:\spark-lab\estudiantes_50_windows.csv")
from pyspark import SparkFiles
ruta = SparkFiles.get("estudiantes_50_windows.csv")
df = spark.read.option("header", True).option("inferSchema", True).csv(ruta)
df.show(10, truncate=False)
print("TOTAL:", df.count())
df.groupBy("Escuela").agg(count("*").alias("Total"),
    avg("Nota").alias("Promedio"),spark_max("Nota").alias("Maximo"),
    spark_min("Nota").alias("Minimo")).show()
df.withColumn("Condicion",when(col("Nota")>=11,"Aprobado").otherwise("Desaprobado"))\
  .groupBy("Condicion").count().show()
df.createOrReplaceTempView("estudiantes")
spark.sql("SELECT Escuela, ROUND(AVG(Nota),2) AS Promedio FROM estudiantes GROUP BY Escuela ORDER BY Promedio DESC").show()
print("CORRELACION:",df.stat.corr("Horas_Estudio","Nota"))
print("PARTICIONES:",df.rdd.getNumPartitions())
spark.stop()
