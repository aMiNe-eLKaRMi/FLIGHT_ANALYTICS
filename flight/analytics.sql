-- Grain journalier pour permettre les filtres sans relancer Spark.
SELECT CAST(flight_date AS STRING) AS day, carrier, origin, destination,
       COUNT(*) AS flights,
       SUM(CASE WHEN cancelled = 1 THEN 1 ELSE 0 END) AS cancelled,
       COUNT(cancelled) AS known_cancelled,
       SUM(CASE WHEN diverted = 1 THEN 1 ELSE 0 END) AS diverted,
       COUNT(arr_delay) AS known_delay,
       SUM(CASE WHEN arr_delay >= 15 THEN 1 ELSE 0 END) AS delayed,
       SUM(COALESCE(arr_delay, 0)) AS delay_sum,
       SUM(CASE WHEN arr_delay < 0 THEN 1 ELSE 0 END) AS early,
       SUM(CASE WHEN arr_delay >= 0 AND arr_delay < 15 THEN 1 ELSE 0 END) AS under15,
       SUM(CASE WHEN arr_delay >= 15 AND arr_delay < 30 THEN 1 ELSE 0 END) AS under30,
       SUM(CASE WHEN arr_delay >= 30 AND arr_delay < 60 THEN 1 ELSE 0 END) AS under60,
       SUM(CASE WHEN arr_delay >= 60 THEN 1 ELSE 0 END) AS over60
FROM flights_history
GROUP BY flight_date, carrier, origin, destination
