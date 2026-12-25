from pathlib import Path

from fastapi.testclient import TestClient

FIXTURE_APK = Path(__file__).parent / "fixtures" / "sample.apk"


def upload_app(client: TestClient, headers: dict[str, str], **overrides):
    data = {
        "name": "Torus TV Browser",
        "category_slug": "tv",
        "description": "متصفح تلفاز مفتوح المصدر.",
        "short_description": "متصفح تلفاز خفيف.",
        "developer": "Torus",
        "source_url": "https://example.com/torus",
        "license": "GPL-3.0",
        "tags": "tv, media",
        "is_open_source": "true",
        "publish": "true",
    }
    data.update(overrides)
    with FIXTURE_APK.open("rb") as handle:
        return client.post(
            "/api/v1/admin/apps",
            headers=headers,
            data=data,
            files={
                "apk": (
                    "sample.apk",
                    handle,
                    "application/vnd.android.package-archive",
                )
            },
        )


def test_health_and_categories(client: TestClient):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    categories = client.get("/api/v1/categories")
    assert categories.status_code == 200
    assert len(categories.json()) == 8
    assert {item["slug"] for item in categories.json()} >= {"tv", "tools", "games"}


def test_admin_requires_token(client: TestClient, admin_headers: dict[str, str]):
    assert client.get("/api/v1/admin/apps").status_code == 401
    assert (
        client.get(
            "/api/v1/admin/apps", headers={"X-Admin-Token": "wrong"}
        ).status_code
        == 401
    )
    assert client.get("/api/v1/admin/apps", headers=admin_headers).status_code == 200


def test_upload_catalog_download_and_web(client: TestClient, admin_headers: dict[str, str]):
    response = upload_app(client, admin_headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["slug"] == "torus-tv-browser"
    assert body["package_name"] == "uk.jj.torustvbrowser"
    assert body["is_published"] is True
    assert body["is_open_source"] is True
    assert body["current_release"]["version_name"] == "1.0.12"
    assert body["current_release"]["version_code"] == 13
    assert len(body["current_release"]["sha256"]) == 64
    assert body["tags"] == ["tv", "media"]

    catalog = client.get("/api/v1/apps")
    assert catalog.status_code == 200
    assert catalog.json()["total"] == 1
    assert catalog.json()["items"][0]["name"] == "Torus TV Browser"

    search = client.get("/api/v1/apps", params={"q": "torus"})
    assert search.json()["total"] == 1
    open_source = client.get("/api/v1/apps", params={"open_source": "true"})
    assert open_source.json()["total"] == 1
    closed = client.get("/api/v1/apps", params={"open_source": "false"})
    assert closed.json()["total"] == 0

    detail = client.get("/api/v1/apps/torus-tv-browser")
    assert detail.status_code == 200
    assert detail.json()["source_url"] == "https://example.com/torus"

    download = client.get("/api/v1/apps/torus-tv-browser/download")
    assert download.status_code == 200
    assert download.content[:2] == b"PK"
    assert download.headers["x-checksum-sha256"] == body["current_release"]["sha256"]
    assert download.headers["content-type"] == "application/vnd.android.package-archive"

    home = client.get("/")
    assert home.status_code == 200
    assert "NOVA FORGE" in home.text
    assert "Torus TV Browser" in home.text

    app_page = client.get("/app/torus-tv-browser")
    assert app_page.status_code == 200
    assert "uk.jj.torustvbrowser" in app_page.text
    assert "GPL-3.0" in app_page.text

    admin_page = client.get("/admin")
    assert admin_page.status_code == 200
    assert "لوحة إدارة" in admin_page.text


def test_reviews_update_rating(client: TestClient, admin_headers: dict[str, str]):
    assert upload_app(client, admin_headers).status_code == 201

    created = client.post(
        "/api/v1/apps/torus-tv-browser/reviews",
        json={"author": "مستخدم", "rating": 5, "comment": "يعمل بامتياز"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["rating"] == 5

    reviews = client.get("/api/v1/apps/torus-tv-browser/reviews")
    assert reviews.status_code == 200
    assert len(reviews.json()) == 1

    detail = client.get("/api/v1/apps/torus-tv-browser").json()
    assert detail["rating_count"] == 1
    assert detail["rating_avg"] == 5.0

    invalid = client.post(
        "/api/v1/apps/torus-tv-browser/reviews",
        json={"author": "x", "rating": 9},
    )
    assert invalid.status_code == 422


def test_versions_and_unpublish(client: TestClient, admin_headers: dict[str, str]):
    assert upload_app(client, admin_headers).status_code == 201

    with FIXTURE_APK.open("rb") as handle:
        duplicate = client.post(
            "/api/v1/admin/apps/torus-tv-browser/releases",
            headers=admin_headers,
            data={"changelog": "duplicate", "publish": "false"},
            files={"apk": ("sample.apk", handle, "application/vnd.android.package-archive")},
        )
    assert duplicate.status_code == 409

    patch = client.patch(
        "/api/v1/admin/apps/torus-tv-browser",
        headers=admin_headers,
        json={"short_description": "وصف محدث", "tags": "tv, player"},
    )
    assert patch.status_code == 200
    assert patch.json()["short_description"] == "وصف محدث"
    assert patch.json()["tags"] == ["tv", "player"]

    hidden = client.post(
        "/api/v1/admin/apps/torus-tv-browser/unpublish", headers=admin_headers
    )
    assert hidden.status_code == 200
    assert hidden.json()["is_published"] is False
    assert client.get("/api/v1/apps/torus-tv-browser").status_code == 404

    stats = client.get("/api/v1/stats").json()
    assert stats["apps"] == 1
    assert stats["published_apps"] == 0
    assert stats["releases"] == 1


def test_invalid_apk_is_rejected(client: TestClient, admin_headers: dict[str, str]):
    response = client.post(
        "/api/v1/admin/apps",
        headers=admin_headers,
        data={"name": "Broken App", "category_slug": "tools"},
        files={"apk": ("broken.apk", b"not an apk", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "APK" in response.json()["detail"]
