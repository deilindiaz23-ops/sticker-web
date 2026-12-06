"""
Convierte imagen / GIF / video a sticker de WhatsApp (WebP 512x512)
cumpliendo los límites oficiales:
  - Estático:  <= 100 KB
  - Animado:   <= 500 KB y <= 10 segundos
Requiere ffmpeg y ffprobe instalados.
"""
import os
import subprocess
import tempfile

SIZE = 512
MAX_STATIC_BYTES = 100 * 1024
MAX_ANIMATED_BYTES = 500 * 1024
MAX_SECONDS = 10
MAX_STICKER_AUDIO_SECONDS = 5  # audio sugerido para sticker animado


class ConversionError(Exception):
    pass


def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise ConversionError(p.stderr[-400:])
    return p.stdout


def probe(path):
    """Devuelve (es_animado, duracion_seg, tiene_audio)."""
    out = _run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,nb_frames,duration", "-of", "csv=p=0", path,
    ])
    has_audio = False
    duration = 0.0
    for line in out.strip().splitlines():
        parts = line.split(",")
        if "audio" in parts:
            has_audio = True
    # segunda pasada para el stream de video
    v = _run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=nb_frames,duration:format=duration",
        "-of", "default=nw=1", path,
    ])
    info = dict(l.split("=", 1) for l in v.strip().splitlines() if "=" in l)
    frames = None
    try:
        frames = int(info.get("nb_frames"))
    except (TypeError, ValueError):
        pass
    try:
        duration = float(info.get("duration") or 0)
    except ValueError:
        duration = 0.0
    if frames is not None:
        animated = frames > 1
    else:
        animated = duration > 0.2
    return animated, duration, has_audio


def _vf(fps=None):
    f = (f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=decrease:flags=lanczos,"
         f"pad={SIZE}:{SIZE}:(ow-iw)/2:(oh-ih)/2:color=0x00000000,format=rgba")
    if fps:
        f = f"fps={fps}," + f
    return f


def to_sticker(input_path, output_path):
    """Convierte y devuelve (output_path, es_animado, tiene_audio_original)."""
    animated, duration, has_audio = probe(input_path)

    if not animated:
        # Estático: bajar calidad hasta <= 100 KB
        for q in (90, 80, 70, 60, 50, 40, 30, 20):
            _run([
                "ffmpeg", "-y", "-v", "error", "-i", input_path,
                "-vf", _vf(), "-frames:v", "1", "-c:v", "libwebp",
                "-lossless", "0", "-quality", str(q), output_path,
            ])
            if os.path.getsize(output_path) <= MAX_STATIC_BYTES:
                return output_path, False, has_audio
        raise ConversionError("No se pudo reducir el sticker estático a 100 KB.")

    # Animado: probar combinaciones de fps / calidad hasta <= 500 KB
    for fps, q in [(15, 60), (15, 45), (12, 40), (10, 35), (10, 25), (8, 20), (6, 15)]:
        _run([
            "ffmpeg", "-y", "-v", "error", "-t", str(MAX_SECONDS), "-i", input_path,
            "-an", "-vf", _vf(fps), "-c:v", "libwebp_anim", "-loop", "0",
            "-lossless", "0", "-quality", str(q), "-compression_level", "6",
            "-preset", "default", output_path,
        ])
        if os.path.getsize(output_path) <= MAX_ANIMATED_BYTES:
            return output_path, True, has_audio
    raise ConversionError("No se pudo reducir el sticker animado a 500 KB.")


def extract_audio(input_path, output_path, seconds=MAX_STICKER_AUDIO_SECONDS):
    """Extrae el audio (primeros N seg) a .ogg/opus para enviarlo por WhatsApp."""
    _run([
        "ffmpeg", "-y", "-v", "error", "-t", str(seconds), "-i", input_path,
        "-vn", "-c:a", "libopus", "-b:a", "48k", output_path,
    ])
    return output_path


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Uso: python sticker_converter.py entrada salida.webp")
        raise SystemExit(1)
    out, anim, aud = to_sticker(sys.argv[1], sys.argv[2])
    print(f"OK -> {out} | animado={anim} | audio_original={aud} | {os.path.getsize(out)/1024:.1f} KB")
