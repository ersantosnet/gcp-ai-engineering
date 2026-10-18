-- ============================================================================
-- Reference Solution (01_semantic_graphs_measures_and_metadata_options)
-- ============================================================================
-- ============================================================================
CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.OrgHierarchyGraph`
  NODE TABLES (
    `bq_graph_workshop.org_departments` AS Department
      KEY (dept_id)
      DEFAULT LABEL OPTIONS (description = "Root corporate division node")
      PROPERTIES (
        dept_id,
        dept_name OPTIONS (description = "Department display name", synonyms = ["division", "org_unit"]),
        allocated_budget_usd,
        MEASURE(SUM(allocated_budget_usd)) AS total_division_budget_usd
      ),
    `bq_graph_workshop.org_teams` AS Team
      KEY (team_id)
      DEFAULT LABEL OPTIONS (description = "Engineering team under a division")
      PROPERTIES (
        team_id,
        team_name,
        headcount,
        cloud_spend_usd,
        MEASURE(SUM(headcount)) AS total_team_headcount,
        MEASURE(SUM(cloud_spend_usd)) AS total_team_cloud_spend_usd,
        MEASURE(AVG(cloud_spend_usd)) AS avg_team_cloud_spend_usd
      )
  )
  EDGE TABLES (
    `bq_graph_workshop.org_teams` AS HasTeam
      KEY (team_id)
      SOURCE KEY (parent_dept_id) REFERENCES Department (dept_id)
      DESTINATION KEY (team_id) REFERENCES Team (team_id)
      LABEL HasTeam
      NO PROPERTIES
  );
