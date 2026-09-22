-- ============================================================================
-- Exercise 02.1: Detecting Shared Device Fraud Rings Across Distinct Persons
-- ============================================================================
-- TASK:
-- Write a standalone GQL query on `bq_graph_workshop.FinGraph` that finds pairs of
-- distinct persons (`p1.person_id < p2.person_id`) who log in from the exact same
-- `Device` (`(p1:Person)-[:UsesDevice]->(d:Device)<-[:UsesDevice]-(p2:Person)`).

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (p1:Person)-[:UsesDevice]->(d:Device)<-[:UsesDevice]-(p2:Person) ...

-- ============================================================================
-- SOLUTION:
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
