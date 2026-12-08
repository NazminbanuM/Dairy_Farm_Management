import os
import qrcode


def generate_farm_qr(app_url):
    """
    Generate one common QR code for the complete Dairy Management System.
    Scanning it opens the deployed website homepage (Dashboard).
    """
    app_url = str(app_url).strip().rstrip("/")

    if not app_url.startswith("https://"):
        raise ValueError("Enter your deployed HTTPS website URL.")

    os.makedirs("assets/qr_codes", exist_ok=True)

    # One common website URL. No animal_id query parameter.
    farm_url = app_url

    qr = qrcode.make(farm_url)
    filename = "assets/qr_codes/dairy_management_system.png"
    qr.save(filename)

    return filename, farm_url
