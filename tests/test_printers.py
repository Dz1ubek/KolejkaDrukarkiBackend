from app.models.user import UserRole


def test_printer_crud_requires_admin_for_mutations(client, create_user, auth_headers):
    assert client.get("/api/v1/printers").status_code == 401

    regular_user = create_user(
        email="printer-user@example.com",
        username="printer_user",
        role=UserRole.USER,
    )
    admin_user = create_user(
        email="printer-admin@example.com",
        username="printer_admin",
        role=UserRole.ADMIN,
    )
    user_headers = auth_headers(regular_user.id)
    admin_headers = auth_headers(admin_user.id)

    # Regular user cannot create a printer
    forbidden_create = client.post(
        "/api/v1/printers",
        headers=user_headers,
        json={"name": "Unauthorized Printer", "model": "Prusa MK4"},
    )
    assert forbidden_create.status_code == 403

    # Admin creates a printer
    created = client.post(
        "/api/v1/printers",
        headers=admin_headers,
        json={
            "name": "Prusa MK4 #1",
            "model": "Prusa MK4",
            "notes": "0.4 mm nozzle",
        },
    )
    assert created.status_code == 201
    printer = created.json()
    printer_id = printer["id"]
    assert printer["status"] == "idle"
    assert printer["nozzle_diameter"] == 0.4
    assert printer["notes"] == "0.4 mm nozzle"

    # Regular user can list and view printers
    listed = client.get("/api/v1/printers", headers=user_headers)
    assert listed.status_code == 200
    assert [entry["id"] for entry in listed.json()] == [printer_id]

    retrieved = client.get(f"/api/v1/printers/{printer_id}", headers=user_headers)
    assert retrieved.status_code == 200
    assert retrieved.json()["name"] == "Prusa MK4 #1"

    # Regular user cannot update or delete a printer
    assert (
        client.patch(
            f"/api/v1/printers/{printer_id}",
            headers=user_headers,
            json={"status": "offline"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/printers/{printer_id}", headers=user_headers).status_code == 403

    # Admin can update and delete
    updated = client.patch(
        f"/api/v1/printers/{printer_id}",
        headers=admin_headers,
        json={"status": "printing", "nozzle_diameter": 0.6, "notes": None},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "printing"
    assert updated.json()["nozzle_diameter"] == 0.6
    assert updated.json()["notes"] is None

    deleted = client.delete(f"/api/v1/printers/{printer_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/printers/{printer_id}", headers=admin_headers).status_code == 404


def test_printer_name_is_unique_and_patch_validates_fields(client, create_user, auth_headers):
    admin_user = create_user(
        email="printer-admin2@example.com",
        username="printer_admin2",
        role=UserRole.ADMIN,
    )
    headers = auth_headers(admin_user.id)

    first = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer One", "model": "Prusa MK4"},
    )
    second = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer Two", "model": "Bambu Lab P1S"},
    )
    assert first.status_code == 201
    assert second.status_code == 201

    duplicate = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer One", "model": "Another model"},
    )
    assert duplicate.status_code == 409

    duplicate_update = client.patch(
        f"/api/v1/printers/{second.json()['id']}",
        headers=headers,
        json={"name": "Printer One"},
    )
    assert duplicate_update.status_code == 409

    invalid_update = client.patch(
        f"/api/v1/printers/{first.json()['id']}",
        headers=headers,
        json={"status": None},
    )
    assert invalid_update.status_code == 422


def test_printer_endpoints_require_authentication(client):
    responses = [
        client.get("/api/v1/printers"),
        client.post(
            "/api/v1/printers",
            json={"name": "No token", "model": "Prusa MK4"},
        ),
        client.get("/api/v1/printers/1"),
        client.patch("/api/v1/printers/1", json={"status": "offline"}),
        client.delete("/api/v1/printers/1"),
    ]
    assert all(response.status_code == 401 for response in responses)
