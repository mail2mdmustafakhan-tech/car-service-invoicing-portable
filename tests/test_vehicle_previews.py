from pathlib import Path

from app import vehicle_previews


def test_verified_reference_needs_exact_make_and_generation():
    black = vehicle_previews.describe({"make": "BMW", "model": "G12", "colour": "BLACK"})
    blue = vehicle_previews.describe({"make": "BMW", "model": "G12", "colour": "أزرق"})
    assert black.reference.filename == blue.reference.filename == "bmw-g12.png"
    assert black.reference.photographed_colour == "black"
    assert black.paint != blue.paint
    for make, model in (("BMW", "740Li"), ("BMW", "G11"), ("Toyota", "G12")):
        assert vehicle_previews.describe({"make": make, "model": model, "colour": ""}).reference is None


def test_clear_import_mixup_is_used_for_reference_selection_only():
    record = {"make": "BMW", "model": "PEARL WHITE", "colour": "G30"}
    corrected = vehicle_previews.describe(record)
    normal = vehicle_previews.describe({"make": "BMW", "model": "G30", "colour": "PEARL WHITE"})
    assert corrected == normal
    assert record["model"] == "PEARL WHITE"


def test_vehicle_upload_overrides_reference_in_list_and_details(shop, web_db):
    from app.db import session

    with session(web_db) as conn:
        conn.execute("UPDATE vehicles SET make='BMW', model='G12', colour='Blue' WHERE id=1")
        conn.commit()
    detail = shop.get("/vehicles/1").text
    assert "Verified model reference" in detail and "Pictured in black" in detail and "Recorded paint Blue" in detail
    assert "bmw-g12.png" in shop.get("/vehicles").text
    photo = Path("app/static/img/vehicles/bmw-g12.png").read_bytes()
    response = shop.post("/vehicles/1/photo", files={"photo": ("example.png", photo, "image/png")})
    assert response.status_code == 200 and "Replace vehicle photo" in response.text
    assert "/vehicles/1/photo?v=" in shop.get("/vehicles").text
    assert shop.get("/vehicles/1/photo").content == photo
    shop.post("/vehicles/1/photo", files={"photo": ("fake.pdf", b"%PDF-1.5", "application/pdf")})
    assert shop.get("/vehicles/1/photo").content == photo
    shop.post("/vehicles/1/photo/remove")
    assert shop.get("/vehicles/1/photo").status_code == 404
    assert "bmw-g12.png" in shop.get("/vehicles").text
