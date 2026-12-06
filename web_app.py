"""
Web para convertir imagen / GIF / video en sticker de WhatsApp (WebP 512x512).
Sube el archivo, descarga el sticker. Si el video trae sonido, también te da
el audio recortado (para el editor de stickers con sonido de WhatsApp).
"""
import base64
import os
import tempfile
from flask import Flask, jsonify, request, render_template_string
from sticker_converter import to_sticker, extract_audio, ConversionError

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB máximo de subida

PAGE = """<!doctype html>
<html lang="es"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Convertidor de stickers para WhatsApp</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--text:#1b1f24;--muted:#5d6670;--accent:#1f9d55;--border:#dfe3e8}
@media (prefers-color-scheme:dark){:root{--bg:#101316;--card:#1a1e23;--text:#eef1f4;--muted:#9aa4af;--accent:#34c06f;--border:#2a3037}}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text);padding:24px 16px}
main{max-width:520px;margin:0 auto}
h1{font-size:1.5rem;margin:0 0 6px}
p.sub{color:var(--muted);margin:0 0 20px;line-height:1.45}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:20px}
.drop{border:2px dashed var(--border);border-radius:12px;padding:28px 12px;text-align:center;cursor:pointer;color:var(--muted)}
.drop.over{border-color:var(--accent);color:var(--accent)}
button{width:100%;margin-top:14px;padding:13px;border:0;border-radius:10px;background:var(--accent);color:#fff;font-size:1rem;font-weight:600;cursor:pointer}
button:disabled{opacity:.5;cursor:default}
#out{margin-top:20px;text-align:center;display:none}
#out img{width:256px;height:256px;object-fit:contain;border-radius:10px;
 background:repeating-conic-gradient(#8883 0 25%,#0000 0 50%) 50%/16px 16px}
.meta{color:var(--muted);font-size:.9rem;margin:8px 0}
a.dl{display:inline-block;margin:4px;padding:10px 16px;border:1px solid var(--accent);border-radius:10px;color:var(--accent);text-decoration:none;font-weight:600}
#err{color:#d33;margin-top:12px;display:none}
.note{color:var(--muted);font-size:.85rem;margin-top:18px;line-height:1.5}
</style></head><body><main>
<h1>Convertidor de stickers</h1>
<p class="sub">Sube una imagen, GIF o video y te lo dejo en formato sticker de WhatsApp (WebP 512×512, dentro de los límites de peso y duración).</p>
<div class="card">
 <label class="drop" id="drop">
  <input id="file" type="file" accept="image/*,video/*" hidden>
  <span id="label">Toca aquí o arrastra tu archivo</span>
 </label>
 <button id="go" disabled>Convertir a sticker</button>
 <div id="err"></div>
 <div id="out">
  <img id="prev" alt="Vista previa del sticker">
  <div class="meta" id="meta"></div>
  <a class="dl" id="dlS" download="sticker.webp">Descargar sticker</a>
  <a class="dl" id="dlA" download="audio.ogg" style="display:none">Descargar audio</a>
 </div>
</div>
<p class="note">Estáticos: máx. 100 KB. Animados: máx. 500 KB y 10 s. Los videos más largos se recortan a 10 s. Tus archivos no se guardan en el servidor.</p>
</main>
<script>
const f=document.getElementById('file'),go=document.getElementById('go'),label=document.getElementById('label'),
drop=document.getElementById('drop'),err=document.getElementById('err'),out=document.getElementById('out');
f.onchange=()=>{if(f.files[0]){label.textContent=f.files[0].name;go.disabled=false;}};
['dragover','dragenter'].forEach(e=>drop.addEventListener(e,ev=>{ev.preventDefault();drop.classList.add('over')}));
['dragleave','drop'].forEach(e=>drop.addEventListener(e,ev=>{ev.preventDefault();drop.classList.remove('over')}));
drop.addEventListener('drop',ev=>{if(ev.dataTransfer.files[0]){f.files=ev.dataTransfer.files;f.onchange();}});
go.onclick=async()=>{
 err.style.display='none';out.style.display='none';go.disabled=true;go.textContent='Convirtiendo… (puede tardar un poco)';
 const fd=new FormData();fd.append('file',f.files[0]);
 try{
  const r=await fetch('/convert',{method:'POST',body:fd});const d=await r.json();
  if(!r.ok)throw new Error(d.error||'Error al convertir');
  document.getElementById('prev').src=d.sticker;
  document.getElementById('dlS').href=d.sticker;
  document.getElementById('meta').textContent=(d.animated?'Sticker animado':'Sticker estático')+' · '+d.size_kb+' KB';
  const a=document.getElementById('dlA');
  if(d.audio){a.href=d.audio;a.style.display='inline-block'}else{a.style.display='none'}
  out.style.display='block';
 }catch(e){err.textContent=e.message;err.style.display='block';}
 go.disabled=false;go.textContent='Convertir a sticker';
};
</script></body></html>"""


def _data_uri(path, mime):
    with open(path, "rb") as fh:
        return f"data:{mime};base64," + base64.b64encode(fh.read()).decode()


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.get("/health")
def health():
    return "ok"


@app.post("/convert")
def convert():
    up = request.files.get("file")
    if not up:
        return jsonify(error="No se recibió ningún archivo."), 400
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "input")
        out = os.path.join(tmp, "sticker.webp")
        up.save(src)
        try:
            _, animated, has_audio = to_sticker(src, out)
            result = {
                "sticker": _data_uri(out, "image/webp"),
                "animated": animated,
                "size_kb": round(os.path.getsize(out) / 1024, 1),
                "audio": None,
            }
            if animated and has_audio:
                aud = os.path.join(tmp, "audio.ogg")
                extract_audio(src, aud)
                result["audio"] = _data_uri(aud, "audio/ogg")
            return jsonify(result)
        except ConversionError as e:
            msg = str(e)
            if "Invalid data" in msg or "could not find codec" in msg.lower():
                return jsonify(error="Ese archivo no es una imagen, GIF o video válido."), 422
            return jsonify(error="No pude reducirlo al tamaño que pide WhatsApp. Prueba con un archivo más corto o simple."), 422
        except Exception:
            app.logger.exception("Error convirtiendo")
            return jsonify(error="Archivo no válido o no soportado."), 400


@app.errorhandler(413)
def too_big(_):
    return jsonify(error="El archivo pesa más de 50 MB."), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
