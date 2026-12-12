"""Web pages for the face archive.

Pages, forms, and JSON live here. Image math is in dip/.
Passwords are in auth.py. Records and photo files are in database.py.
Ranking is in matching.py.
"""

from __future__ import annotations

import base64
import io
import socket
import time
from functools import wraps
from pathlib import Path

import numpy as np
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from PIL import Image, ImageOps, UnidentifiedImageError

import dip
import matching
from auth import hash_password, verify_password
from database import (
    DB_PATH,
    FACES,
    create_profile,
    delete_profile,
    get_admin_by_id,
    get_admin_by_username,
    get_profile,
    init_db,
    list_profiles,
    list_profiles_for_match,
    load_face,
    load_secret,
    remove_face,
    save_face,
    set_admin_password,
    update_profile,
)

ROOT = Path(__file__).resolve().parent
app = Flask(
    __name__,
    template_folder=str(ROOT / "templates"),
    static_folder=str(ROOT / "static"),
)
app.config.update(
    MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    TEMPLATES_AUTO_RELOAD=True,
    SECRET_KEY=load_secret(),
)

EMPTY_PERSON = {
    "full_name": "",
    "person_code": "",
    "department": "",
    "phone": "",
    "notes": "",
}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def clean_text(value: str | None, limit: int) -> str:
    return (value or "").strip()[:limit]


def person_from_form() -> dict[str, str]:
    return {
        "full_name": clean_text(request.form.get("full_name"), 120),
        "person_code": clean_text(request.form.get("person_code"), 40),
        "department": clean_text(request.form.get("department"), 80),
        "phone": clean_text(request.form.get("phone"), 40),
        "notes": clean_text(request.form.get("notes"), 500),
    }


def read_image(storage) -> Image.Image:
    if storage is None or not storage.filename:
        raise ValueError("Choose an image from the camera or a file.")
    try:
        opened = Image.open(storage.stream)
        opened.load()
        rgb = ImageOps.exif_transpose(opened).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(
            "That file is not a readable image. Use the camera button or a JPEG."
        ) from exc
    if min(rgb.size) < 32:
        raise ValueError("That image is too small. Use a clearer portrait.")
    return rgb


def store_portrait(image: Image.Image) -> str:
    saved = dip.center_square(image)
    saved.thumbnail((800, 800), dip.RESAMPLE)
    return save_face(saved)


def encode_jpeg_uri(rgb: np.ndarray, quality: int = 85) -> str:
    array = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    picture = Image.fromarray(array, mode="RGB")
    buffer = io.BytesIO()
    picture.save(buffer, format="JPEG", quality=quality)
    payload = base64.b64encode(buffer.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + payload


def parse_filter_form() -> tuple[str, int, float]:
    mode = request.form.get("mode", "mean")
    if mode not in {"mean", "gaussian", "both"}:
        raise ValueError("Choose a mean filter, a Gaussian filter, or both.")
    try:
        ksize = int(request.form.get("ksize", 5))
        sigma = float(request.form.get("sigma", 1.2))
    except ValueError as exc:
        raise ValueError("Kernel size and sigma must be numbers.") from exc
    if ksize not in {3, 5, 7, 9}:
        raise ValueError("Kernel size must be 3, 5, 7, or 9.")
    sigma = min(max(sigma, 0.3), 4.0)
    return mode, ksize, sigma


def display_panels(original: np.ndarray, stages: dict[str, np.ndarray], mode: str) -> list[dict]:
    panels = [{"title": "Original", "image": encode_jpeg_uri(original)}]
    if mode == "both":
        panels.append({"title": "After mean filter", "image": encode_jpeg_uri(stages["mean"])})
    labels = {
        "mean": "After mean filter",
        "gaussian": "After Gaussian filter",
        "both": "After mean, then Gaussian",
    }
    panels.append({"title": labels[mode], "image": encode_jpeg_uri(stages["final"])})
    panels.append(
        {
            "title": "Grayscale used for matching",
            "image": encode_jpeg_uri(dip.gray_to_rgb(dip.to_gray(stages["final"]))),
        }
    )
    return panels


def lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("home"))
    if request.method == "POST":
        username = clean_text(request.form.get("username"), 80)
        password = request.form.get("password") or ""
        admin = get_admin_by_username(username)
        if admin is None or not verify_password(password, admin["password_hash"]):
            flash("Unknown username or password.", "error")
            return render_template("login.html"), 401
        session.clear()
        session["admin_id"] = admin["id"]
        session["admin_name"] = admin["username"]
        return redirect(url_for("home"))
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():
    return render_template("home.html", profiles=list_profiles())


@app.route("/enroll", methods=["GET", "POST"])
@login_required
def enroll():
    if request.method == "POST":
        person = person_from_form()
        if not person["full_name"]:
            flash("Name is required.", "error")
            return render_template("enroll.html", values=person), 400
        try:
            image_file = store_portrait(read_image(request.files.get("photo")))
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("enroll.html", values=person), 400
        profile_id = create_profile(person, image_file)
        flash("Profile saved.", "ok")
        return redirect(url_for("profile", profile_id=profile_id))
    return render_template("enroll.html", values=EMPTY_PERSON)


@app.route("/profiles/<int:profile_id>")
@login_required
def profile(profile_id: int):
    row = get_profile(profile_id)
    if row is None:
        abort(404)
    return render_template("profile.html", profile=row)


@app.route("/profiles/<int:profile_id>/edit", methods=["POST"])
@login_required
def edit_profile(profile_id: int):
    row = get_profile(profile_id)
    if row is None:
        abort(404)
    person = person_from_form()
    if not person["full_name"]:
        flash("Name is required.", "error")
        return redirect(url_for("profile", profile_id=profile_id))
    image_file = row["image_file"]
    new_file = None
    photo = request.files.get("photo")
    if photo and photo.filename:
        try:
            new_file = store_portrait(read_image(photo))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("profile", profile_id=profile_id))
        image_file = new_file
    update_profile(profile_id, person, image_file)
    if new_file and row["image_file"] != new_file:
        remove_face(row["image_file"])
    flash("Profile updated.", "ok")
    return redirect(url_for("profile", profile_id=profile_id))


@app.route("/profiles/<int:profile_id>/delete", methods=["POST"], endpoint="delete_profile")
@login_required
def delete_profile_page(profile_id: int):
    row = get_profile(profile_id)
    if row is None:
        abort(404)
    delete_profile(profile_id)
    remove_face(row["image_file"])
    flash("Profile deleted.", "ok")
    return redirect(url_for("home"))


@app.route("/scan", endpoint="scan")
@login_required
def scan_page():
    return render_template("scan.html")


@app.route("/password", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        current = request.form.get("current") or ""
        new = request.form.get("new") or ""
        if len(new) < 6:
            flash("Use at least 6 characters.", "error")
            return render_template("password.html"), 400
        admin = get_admin_by_id(session["admin_id"])
        if admin is None or not verify_password(current, admin["password_hash"]):
            flash("Current password is wrong.", "error")
            return render_template("password.html"), 400
        set_admin_password(admin["id"], hash_password(new))
        flash("Password updated.", "ok")
        return redirect(url_for("home"))
    return render_template("password.html")


@app.route("/faces/<filename>")
@login_required
def face_file(filename: str):
    if len(filename) != 36 or not filename.endswith(".jpg"):
        abort(404)
    stem = filename[:-4]
    if not all(ch in "0123456789abcdef" for ch in stem):
        abort(404)
    return send_from_directory(FACES, filename)


@app.route("/api/match", methods=["POST"])
@login_required
def match():
    try:
        mode, ksize, sigma = parse_filter_form()
        query = read_image(request.files.get("photo"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    started = time.perf_counter()
    enrolled = []
    for record in list_profiles_for_match():
        portrait = load_face(record["image_file"])
        if portrait is not None:
            enrolled.append((record, portrait))
    result = matching.scan(query, enrolled, mode, ksize, sigma)

    matches = []
    for index, item in enumerate(result["ranked"][:5], start=1):
        record = dict(item["record"])
        record.update(
            {
                "rank": index,
                "score": round(item["score"], 4),
                "percent": round(max(item["score"], 0.0) * 100, 1),
                "confidence": matching.confidence_band(item["score"]),
                "photo_url": url_for("face_file", filename=record["image_file"]),
                "filtered": encode_jpeg_uri(item["filtered"], quality=80),
            }
        )
        if index == 1:
            record["difference"] = encode_jpeg_uri(
                dip.absolute_difference(result["query_gray"], item["gray"]),
                quality=80,
            )
        matches.append(record)

    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return jsonify(
        mode=mode,
        ksize=ksize,
        sigma=round(sigma, 2),
        kernels={
            name: np.round(kernel, 6).tolist()
            for name, kernel in result["kernels"].items()
        },
        panels=display_panels(result["original"], result["stages"], mode),
        matches=matches,
        compared=len(result["ranked"]),
        elapsed_ms=elapsed_ms,
    )


@app.errorhandler(413)
def too_large(_error):
    message = "Image must be under 8 MB."
    if request.path.startswith("/api/"):
        return jsonify(error=message), 413
    flash(message, "error")
    return redirect(request.referrer or url_for("home"))


init_db()


if __name__ == "__main__":
    print("This computer: http://127.0.0.1:5000")
    print(f"Phone on the same Wi-Fi: http://{lan_ip()}:5000")
    print("Admin login: admin / admin123")
    app.run(host="0.0.0.0", port=5000, debug=False)
