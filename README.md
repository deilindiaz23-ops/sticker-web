# Bot de stickers para WhatsApp

Envías una imagen, GIF o video al bot y te devuelve un sticker listo, cumpliendo los límites de WhatsApp:

| Tipo | Formato | Límite |
|---|---|---|
| Estático | WebP 512x512 | 100 KB |
| Animado | WebP 512x512 | 500 KB, máx. 10 s |

Usa la **API oficial (Cloud API de Meta)**, así que cumple los términos de WhatsApp y no arriesga baneos.

## Sobre el audio
Los "stickers con sonido" se crean **dentro de la app** de WhatsApp y la API oficial no permite enviarlos.
Si tu video trae audio, el bot te manda el sticker **y** el audio recortado (5 s, .ogg),
para que los uses en el editor de WhatsApp cuando la función te aparezca (se está activando gradualmente).

## Instalación
1. Instala ffmpeg (`sudo apt install ffmpeg`) y Python 3.10+.
2. `pip install -r requirements.txt`
3. Copia `.env.example` a `.env` y rellena los datos (los obtienes en developers.facebook.com → WhatsApp → API Setup).
4. Ejecuta: `export $(cat .env | xargs) && gunicorn -b 0.0.0.0:8000 whatsapp_bot:app`
5. Expón el puerto con HTTPS (Render, Railway, un VPS, o `ngrok http 8000` para pruebas).
6. En Meta → WhatsApp → Configuration: Callback URL = `https://TU-DOMINIO/webhook`, Verify token = el de tu `.env`, y suscríbete al campo `messages`.

## Probar solo el convertidor (sin WhatsApp)
`python sticker_converter.py mi_video.mp4 salida.webp`

## Notas
- Con la Cloud API, el bot solo puede responder dentro de las 24 h posteriores al mensaje del usuario (suficiente para este uso).
- Para guardar los stickers en packs propios del usuario necesitarías una app de stickers de terceros; el bot los envía como mensajes sueltos, que el usuario puede guardar tocando el sticker.
