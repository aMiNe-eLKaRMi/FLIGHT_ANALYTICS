package flight

import org.apache.spark.graphx.{Edge, Graph, VertexId}
import org.apache.spark.sql.SparkSession

final case class InputRoute(src: String, dst: String, weight: Long)
final case class GraphRoute(origin: String, destination: String, weight: Long)
final case class GraphVertex(vertex_id: VertexId, code: String)
final case class GraphHub(
    code: String,
    vertex_id: VertexId,
    incoming: Int,
    outgoing: Int,
    degree: Int,
    inbound_flights: Long,
    outbound_flights: Long,
    total_flights: Long)
final case class GraphMetrics(
    graph_engine: String,
    id_strategy: String,
    vertices: Long,
    edges: Long,
    route_flights: Long,
    degree_total: Long)

object GraphXJob {
  def main(args: Array[String]): Unit = {
    require(args.length == 2, "Usage: GraphXJob <SQL-route-parquet> <output-directory>")
    val spark = SparkSession.builder().appName("Flight Analytics native GraphX").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    import spark.implicits._

    val sc = spark.sparkContext
    val input = spark.read.parquet(args(0)).select("src", "dst", "weight").as[InputRoute]
    val weightedPairs = input.rdd
      .filter(route => route.src != route.dst && route.weight > 0)
      .map(route => ((route.src, route.dst), route.weight))
      .reduceByKey(_ + _)
      .cache()

    val codes = weightedPairs.keys.flatMap { case (src, dst) => Iterator(src, dst) }
      .distinct()
      .collect()
      .sorted
    require(codes.nonEmpty, "GraphX ne peut pas construire un graphe vide.")

    // One-based IDs assigned from sorted IATA codes are stable across runs.
    val vertexPairs: Array[(VertexId, String)] = codes.zipWithIndex.map {
      case (code, index) => (index.toLong + 1L, code)
    }
    val vertexIdByCode = vertexPairs.iterator.map { case (id, code) => (code, id) }.toMap
    val codeByVertexId = vertexPairs.iterator.map { case (id, code) => (id, code) }.toMap
    val broadcastIds = sc.broadcast(vertexIdByCode)
    val broadcastCodes = sc.broadcast(codeByVertexId)

    val vertices = sc.parallelize(vertexPairs, math.max(1, math.min(vertexPairs.length, sc.defaultParallelism)))
    val edges = weightedPairs.map { case ((src, dst), weight) =>
      Edge(broadcastIds.value(src), broadcastIds.value(dst), weight)
    }
    val graph = Graph(vertices, edges).cache()

    val vertexCount = graph.vertices.count()
    val edgeCount = graph.edges.count()
    val incoming = graph.inDegrees.collectAsMap()
    val outgoing = graph.outDegrees.collectAsMap()
    val degrees = graph.degrees.collectAsMap()
    val weightedTraffic = graph.aggregateMessages[(Long, Long)](
      context => {
        context.sendToSrc((context.attr, 0L))
        context.sendToDst((0L, context.attr))
      },
      (left, right) => (left._1 + right._1, left._2 + right._2))
      .collectAsMap()

    val hubRows = vertexPairs.map { case (id, code) =>
      val traffic = weightedTraffic.getOrElse(id, (0L, 0L))
      GraphHub(code, id, incoming.getOrElse(id, 0), outgoing.getOrElse(id, 0),
        degrees.getOrElse(id, 0), traffic._2, traffic._1, traffic._1 + traffic._2)
    }.sortBy(row => (-row.degree, row.code))

    val routeRows = graph.edges.map { edge =>
      GraphRoute(broadcastCodes.value(edge.srcId), broadcastCodes.value(edge.dstId), edge.attr)
    }
    val routeFlights = graph.edges.map(_.attr).fold(0L)(_ + _)
    val degreeTotal = graph.degrees.map(_._2.toLong).fold(0L)(_ + _)
    val metrics = Seq(GraphMetrics("Apache Spark GraphX", "lexicographic IATA code, one-based", vertexCount,
      edgeCount, routeFlights, degreeTotal))
    val output = args(1)

    spark.createDataset(vertexPairs.map { case (id, code) => GraphVertex(id, code) }.toSeq)
      .write.mode("overwrite").parquet(s"$output/vertices")
    spark.createDataset(routeRows).orderBy("origin", "destination")
      .write.mode("overwrite").parquet(s"$output/routes")
    spark.createDataset(hubRows.toSeq)
      .write.mode("overwrite").parquet(s"$output/hubs")
    spark.createDataset(metrics)
      .write.mode("overwrite").parquet(s"$output/metrics")

    println(s"GRAPHX_RESULT vertices=$vertexCount edges=$edgeCount route_flights=$routeFlights degree_total=$degreeTotal")
    graph.unpersist()
    weightedPairs.unpersist()
    broadcastIds.destroy()
    broadcastCodes.destroy()
    spark.stop()
  }
}
