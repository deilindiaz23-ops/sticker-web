"""
Bot de WhatsApp (API oficial Cloud API de Meta) que convierte
imágenes, GIFs y videos en stickers. Cumple los términos de WhatsApp.

Si el video trae audio, además del sticker te envía el audio ya recortado
para que lo adjuntes como "sticker con sonido" desde el editor de WhatsApp
(esa función solo existe dentro de la app; la API no permite crearlos).
"""
import os
import tempfile
import threading
import requests
from flask import Flask, request
from sticker_converter import to_sticker, extract_audio, ConversionError

VERIFY_TOKEN = os.environ["VERIFY_TOKEN"]          # el que tú eliges
ACCESS_TOKEN = os.environ["WHATSAPP_TOKEN"]        # token permanente de Meta
PHONE_NUMBER_ID = os.environ["PHONE_NUMBER_ID"]    # ID del número de WhatsApp Business
GRAPH = "https://graph.facebook.com/v21.0"
HEADERS = {"Authorization": f"Bearer {ACCESS_TOKEN}"}

app = Flask(__name__)
SEEN = set()  # evita procesar dos veces el mismo mensaje si Meta reintenta


def send_text(to, body):
    requests.post(f"{GRAPH}/{PHONE_NUMBER_ID}/messages", headers=HEADERS, json={
        "messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body},
    }, timeout=30)


def upload_media(path, mime):
    with open(path, "rb") as f:
        r = requests.post(
            f"{GRAPH}/{PHONE_NUMBER_ID}/media", headers=HEADERS,
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": (os.path.basename(path), f, mime)}, timeout=60)
    r.raise_for_status()
    return r.json()["id"]


def send_media(to, kind, media_id):
    requests.post(f"{GRAPH}/{PHONE_NUMBER_ID}/messages", headers=HEADERS, json={
        "messaging_product": "whatsapp", "to": to, "type": kind, kind: {"id": media_id},
    }, timeout=30)


def download_media(media_id, dest):
    meta = requests.get(f"{GRAPH}/{media_id}", headers=HEADERS, timeout=30).json()
    r = requests.get(meta["url"], headers=HEADERS, timeout=120)
    r.raise_for_status()
    with open(dest, "wb") as f:
        f.write(r.content)


def handle_message(msg):
    sender = msg["from"]
    mtype = msg.get("type")

    if mtype == "text":
        send_text(sender, "Envíame una imagen, GIF o video y te lo devuelvo como sticker 🎨")
        return
    if mtype not in ("image", "video", "document", "sticker"):
        send_text(sender, "Solo puedo convertir imágenes, GIFs y videos.")
        return

    media_id = msg[mtype]["id"]
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "input")
        out = os.path.join(tmp, "sticker.webp")
        try:
            download_media(media_id, src)
            _, animated, has_audio = to_sticker(src, out)
            send_media(sender, "sticker", upload_media(out, "image/webp"))

            if has_audio and animated:
                audio = os.path.join(tmp, "audio.ogg")
                extract_audio(src, audio)
                send_media(sender, "audio", upload_media(audio, "audio/ogg"))
                send_text(sender,
                    "🔊 Tu video tenía sonido. Te mandé el audio recortado. Para un "
                    "sticker con sonido: crea el sticker desde el teclado de stickers "
                    "de WhatsApp y toca el botón de audio (si ya te aparece la función).")
        except ConversionError as e:
            send_text(sender, f"No pude convertirlo: {e}")
        except Exception:
            app.logger.exception("Error procesando mensaje")
            send_text(sender, "Ocurrió un error. Intenta con otro archivo.")


@app.get("/webhook")
def verify():
    if (request.args.get("hub.mode") == "subscribe"
            and request.args.get("hub.verify_token") == VERIFY_TOKEN):
        return request.args.get("hub.challenge", ""), 200
    return "Forbidden", 403


@app.post("/webhook")
def webhook():
    data = request.get_json(silent=True) or {}
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("id") in SEEN:
                    continue
                SEEN.add(msg.get("id"))
                if len(SEEN) > 5000:
                    SEEN.clear()
                # responder 200 rápido a Meta y convertir en segundo plano
                threading.Thread(target=handle_message, args=(msg,), daemon=True).start()
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
