import os
import cv2
import numpy as np
from flask import Flask, request, render_template, redirect, url_for, send_file, flash
from io import BytesIO
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = "uploads"
ALLOWED_EXT = {"png", "bmp"}  # prefer lossless formats
MAX_MESSAGE_LEN = 10000  # characters (practical safety cap)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = "replace-this-with-a-random-secret"  # change in production
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in ALLOWED_EXT


# Convert string to bit list
def text_to_bits(s):
    b = ''.join([format(ord(c), "08b") for c in s])
    return [int(bit) for bit in b]


# Convert bit list to string
def bits_to_text(bits):
    if len(bits) % 8 != 0:
        return None
    chars = []
    for i in range(0, len(bits), 8):
        byte = bits[i:i+8]
        val = int(''.join(str(x) for x in byte), 2)
        chars.append(chr(val))
    return ''.join(chars)


def encode_image(image: np.ndarray, message: str) -> np.ndarray:
    h, w, c = image.shape
    total_pixels = h * w
    # We'll store a 32-bit length header (number of message bits) followed by bits
    message_bytes = message
    if len(message_bytes) > MAX_MESSAGE_LEN:
        raise ValueError("Message too long.")
    message_bits = text_to_bits(message_bytes)
    msg_len = len(message_bits)
    if msg_len > total_pixels * c - 32:
        raise ValueError("Image too small for this message.")
    # header: 32-bit length
    header = [int(b) for b in format(msg_len, "032b")]
    payload = header + message_bits
    # Flatten image channels
    flat = image.flatten()
    for i, bit in enumerate(payload):
        flat[i] = (flat[i] & ~1) | bit  # set LSB
    encoded = flat.reshape(image.shape)
    return encoded


def decode_image(image: np.ndarray) -> str:
    flat = image.flatten()
    # first 32 bits -> length
    header_bits = [int(flat[i] & 1) for i in range(32)]
    msg_len = int(''.join(str(b) for b in header_bits), 2)
    if msg_len <= 0:
        return ""
    bits = [int(flat[32 + i] & 1) for i in range(msg_len)]
    text = bits_to_text(bits)
    return text or ""


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/encode", methods=["GET", "POST"])
def encode():
    if request.method == "POST":
        file = request.files.get("image")
        message = request.form.get("message", "")
        if not file or file.filename == "":
            flash("Please choose an image file.")
            return redirect(request.url)
        if not allowed_file(file.filename):
            flash("Unsupported file type. Use PNG or BMP.")
            return redirect(request.url)
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)

        img = cv2.imread(filepath, cv2.IMREAD_UNCHANGED)
        if img is None:
            flash("Unable to read image.")
            return redirect(request.url)
        # Convert to 3-channel BGR if single channel or has alpha
        if len(img.shape) == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        elif img.shape[2] == 4:
            # drop alpha: easier
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        try:
            encoded = encode_image(img.copy(), message)
        except ValueError as e:
            flash(str(e))
            return redirect(request.url)
        # write to memory buffer as PNG
        is_success, buf = cv2.imencode(".png", encoded)
        if not is_success:
            flash("Failed to encode output image.")
            return redirect(request.url)
        io_buf = BytesIO(buf.tobytes())
        io_buf.seek(0)
        return send_file(io_buf, mimetype="image/png", as_attachment=True, download_name="stego.png")
    return render_template("encode.html")


@app.route("/decode", methods=["GET", "POST"])
def decode():
    if request.method == "POST":
        file = request.files.get("image")
        if not file or file.filename == "":
            flash("Please choose an image file.")
            return redirect(request.url)
        if not allowed_file(file.filename):
            flash("Unsupported file type. Use PNG or BMP.")
            return redirect(request.url)
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)
        img = cv2.imread(filepath, cv2.IMREAD_UNCHANGED)
        if img is None:
            flash("Unable to read image.")
            return redirect(request.url)
        if len(img.shape) == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        elif img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        message = decode_image(img)
        return render_template("decode.html", message=message)
    return render_template("decode.html", message=None)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
