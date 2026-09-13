"""Simulates inbound Google Cloud Pub/Sub and Eventarc triggers for Ambient Agents."""

import base64
import json


def create_pubsub_push_payload(data_dict: dict, message_id: str = "msg_12345") -> dict:
  """Builds a standardized Google Cloud Pub/Sub push subscription JSON payload."""
  raw_bytes = json.dumps(data_dict).encode("utf-8")
  encoded_data = base64.b64encode(raw_bytes).decode("utf-8")
  return {
      "message": {
          "data": encoded_data,
          "messageId": message_id,
          "publishTime": "2026-09-13T01:00:00Z",
          "attributes": {
              "source": "cloud-storage-notifications",
              "eventType": "OBJECT_FINALIZE",
          },
      },
      "subscription": "projects/my-project/subscriptions/ambient-agent-sub",
  }


def create_eventarc_cloudevent(data_dict: dict, event_id: str = "evt_98765") -> dict:
  """Builds a standardized Eventarc CloudEvent JSON payload."""
  return {
      "specversion": "1.0",
      "type": "google.cloud.storage.object.v1.finalized",
      "source": "//storage.googleapis.com/projects/_/buckets/incoming-invoices",
      "id": event_id,
      "time": "2026-09-13T01:00:00Z",
      "datacontenttype": "application/json",
      "data": data_dict,
  }


def decode_pubsub_payload(push_payload: dict) -> dict:
  """Decodes a Pub/Sub push message payload as done automatically by ADK api_server."""
  encoded = push_payload["message"]["data"]
  decoded_bytes = base64.b64decode(encoded)
  return json.loads(decoded_bytes.decode("utf-8"))


if __name__ == "__main__":
  sample_event = {
      "bucket": "incoming-invoices-us-central1",
      "name": "invoices/2026/09/invoice_48291.pdf",
      "size_bytes": 145020,
      "content_type": "application/pdf",
  }

  payload = create_pubsub_push_payload(sample_event)
  print("=" * 70)
  print("📡 Simulated Google Cloud Pub/Sub Push Payload:")
  print("=" * 70)
  print(json.dumps(payload, indent=2))

  decoded = decode_pubsub_payload(payload)
  print("\n" + "=" * 70)
  print("🔓 Decoded Event Data (Received by Ambient Agent):")
  print("=" * 70)
  print(json.dumps(decoded, indent=2))
