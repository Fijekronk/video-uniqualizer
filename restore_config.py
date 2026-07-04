#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recovery script to restore vector_search_config.json after setup crash.
Run once to regenerate the configuration file.
"""
import json

# Hardcoded values from console output
PROJECT_NUMBER = "787334824606"  # From endpoint name
PROJECT_ID = "uniquevideo-482119"
REGION = "us-central1"
INDEX_ID = "1004348896391987200"
ENDPOINT_ID = "9015065160926101504"
DEPLOYED_INDEX_ID = "video_scenes_deployed"

# Construct resource names
index_resource_name = f"projects/{PROJECT_NUMBER}/locations/{REGION}/indexes/{INDEX_ID}"
endpoint_resource_name = f"projects/{PROJECT_NUMBER}/locations/{REGION}/indexEndpoints/{ENDPOINT_ID}"

# Create config
config = {
    "index_resource_name": index_resource_name,
    "index_id": INDEX_ID,
    "endpoint_resource_name": endpoint_resource_name,
    "endpoint_id": ENDPOINT_ID,
    "deployed_index_id": DEPLOYED_INDEX_ID,
    "project_id": PROJECT_ID,
    "region": REGION,
    "is_deployed": False  # Cost control: not deployed by default
}

# Write to file
output_file = "vector_search_config.json"
with open(output_file, 'w') as f:
    json.dump(config, f, indent=2)

print("=" * 70)
print("  VECTOR SEARCH CONFIG RESTORED")
print("=" * 70)
print(f"\nCreated: {output_file}")
print(f"\nConfiguration:")
print(f"  Index ID: {INDEX_ID}")
print(f"  Endpoint ID: {ENDPOINT_ID}")
print(f"  Deployed: False (cost control)")
print(f"\nFull paths:")
print(f"  Index: {index_resource_name}")
print(f"  Endpoint: {endpoint_resource_name}")
print("\nYou can now run search.py")
print("=" * 70)
