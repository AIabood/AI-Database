import os
import time
import httpx

BASE = "http://127.0.0.1:8000"
mysql_password = os.environ.get("MYSQL_PASSWORD")
if not mysql_password:
    raise SystemExit("Set MYSQL_PASSWORD before running this integration test.")

client = httpx.Client(timeout=30.0)

# 1) Create project
print('Creating project...')
resp = client.post(f"{BASE}/api/projects", json={
    "name": "ECommerce-Test",
    "description": "Integration test project",
    "project_type": "ecommerce",
})
print('Create status:', resp.status_code)
print(resp.text)
if resp.status_code != 200:
    raise SystemExit('Failed to create project')
proj = resp.json()
project_id = proj.get('id')
print('Project ID:', project_id)

# small pause
time.sleep(0.5)

# 2) Connect schema using provided credentials
print('Connecting schema to MySQL...')
conn_payload = {
    "host": "127.0.0.1",
    "port": 3306,
    "database": "ECommerce",
    "username": "root",
    "password": mysql_password,
}
resp = client.post(f"{BASE}/api/projects/{project_id}/schema/connect", json=conn_payload)
print('Connect status:', resp.status_code)
print(resp.text)
if resp.status_code != 200:
    raise SystemExit('Failed to connect and introspect schema')

# 3) Call AI understand (this will use Gemini since .env sets provider to gemini)
print('Calling AI / understand... (may take a few seconds)')
resp = client.post(f"{BASE}/api/projects/{project_id}/ai/understand")
print('AI status:', resp.status_code)
print(resp.text)

print('Done')
