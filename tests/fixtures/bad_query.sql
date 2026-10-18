-- Negative Fixture: Invalid 2-arg AI.IF and retired model
SELECT
  AI.IF('Is this urgent?', ticket_text, connection_id => 'DEFAULT') AS is_urgent
FROM `my_project.my_dataset.tickets`;
