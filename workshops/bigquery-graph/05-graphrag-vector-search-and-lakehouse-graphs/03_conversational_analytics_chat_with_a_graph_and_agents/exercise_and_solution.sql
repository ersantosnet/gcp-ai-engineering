-- ============================================================================
-- Exercise 05.3: Enriching `FinGraph` with Natural-Language Synonyms for `graph-chat`
-- ============================================================================
-- TASK:
-- Write a `CREATE OR REPLACE PROPERTY GRAPH` statement for `bq_graph_workshop.FinGraph_ChatReady`
-- over `persons`, `accounts`, and `person_owns_account` adding `DEFAULT LABEL OPTIONS(description=...)`
-- and `OPTIONS(description=..., synonyms=['beneficiary', 'account_holder'])` on `full_name`.

-- [STARTER TODO]:
-- CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.FinGraph_ChatReady` ...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.FinGraph_ChatReady`
  NODE TABLES (
    `bq_graph_workshop.persons` AS Person
      KEY (person_id)
      DEFAULT LABEL OPTIONS (description = "Customer or corporate entity profile")
      PROPERTIES (
        person_id,
        full_name OPTIONS (description = "Full legal name of the person", synonyms = ["beneficiary", "account_holder"]),
        risk_tier OPTIONS (description = "AML compliance risk classification", synonyms = ["aml_risk", "kyc_tier"])
      ),
    `bq_graph_workshop.accounts` AS Account
      KEY (account_id)
      DEFAULT LABEL OPTIONS (description = "Bank depository or clearing account")
      PROPERTIES (
        account_id,
        bank_name,
        balance_usd OPTIONS (description = "Current account balance in USD", synonyms = ["deposit_balance", "funds"]),
        MEASURE(SUM(balance_usd)) AS total_balance_usd
      )
  )
  EDGE TABLES (
    `bq_graph_workshop.person_owns_account` AS Owns
      KEY (ownership_id)
      SOURCE KEY (person_id) REFERENCES Person (person_id)
      DESTINATION KEY (account_id) REFERENCES Account (account_id)
      DEFAULT LABEL OPTIONS (description = "Legal or beneficial ownership link between Person and Account")
      PROPERTIES (ownership_id, role_type)
  );
