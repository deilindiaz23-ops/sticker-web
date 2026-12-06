# Versión web (gratis, sin Meta ni verificaciones)

Sube imagen, GIF o video -> descarga el sticker WebP listo (512x512, dentro de los límites).

## Publicarla gratis en Render
1. Sube esta carpeta a un repositorio de GitHub.
2. En render.com: New -> Web Service -> tu repositorio. Language: **Docker**. Plan: **Free**.
3. No necesita variables de entorno. Cuando diga "Live", abre la dirección que te da Render.

## Probarla en tu PC (opcional)
Necesitas Python y ffmpeg instalados:
    pip install -r requirements.txt
    python web_app.py
y abre http://localhost:8000

## Pasar el sticker a WhatsApp
WhatsApp no permite enviar un .webp suelto como sticker. Importa el archivo con una app de stickers
(por ejemplo Sticker Maker) y agrégalo a un pack de WhatsApp.
