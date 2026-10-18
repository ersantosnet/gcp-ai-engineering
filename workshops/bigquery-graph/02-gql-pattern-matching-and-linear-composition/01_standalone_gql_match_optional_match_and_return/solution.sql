-- ============================================================================
-- Reference Solution (01_standalone_gql_match_optional_match_and_return)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p1:Person)-[u1:UsesDevice]->(d:Device)<-[u2:UsesDevice]-(p2:Person)
WHERE p1.person_id < p2.person_id
RETURN
  d.device_id AS shared_device_id,
  d.device_fingerprint AS fingerprint,
  p1.full_name AS person_1,
  p2.full_name AS person_2,
  u1.last_seen_ip AS shared_ip_address;
