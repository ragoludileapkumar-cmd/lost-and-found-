async def test_health_endpoint_demo_mode(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["mode"] == "demo"


async def test_admin_settings_update_and_audit_log(client, fake_db):
    resp = await client.patch(
        "/api/v1/admin/settings",
        headers={"Authorization": "Bearer token-admin"},
        json={
            "matching_weights": {"vec": 0.4, "attr": 0.2, "cat": 0.15, "loc": 0.15, "time": 0.1},
            "valuable_threshold_inr": 4000,
            "lockout_max_attempts": 4,
        },
    )
    assert resp.status_code == 200
    inst = fake_db.store["institutions"][0]
    assert inst["valuable_threshold_inr"] == 4000
    assert inst["lockout_max_attempts"] == 4
    assert any(a["action"] == "institution_settings_updated" for a in fake_db.store["audit_logs"])


async def test_analytics_summary_endpoint(client):
    resp = await client.get(
        "/api/v1/analytics/summary",
        headers={"Authorization": "Bearer token-ananya"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "zone_heatmap" in data
    assert len(data["zone_heatmap"]) == 2
