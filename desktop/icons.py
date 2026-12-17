"""Renderiza a marca vetorial existente para os formatos das plataformas."""
from io import BytesIO
from pathlib import Path
from cairosvg import svg2png
from PIL import Image

root = Path(__file__).resolve().parent
web = root.parent / "web"
svg = (web / "favicon.svg").read_bytes()
def icon(size):
    return Image.open(BytesIO(svg2png(bytestring=svg,output_width=size,output_height=size))).convert("RGBA")

icon(1024).save(root/"Nexo.icns")
icon(256).save(root/"Nexo.ico",sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
icon(180).save(web/"apple-touch-icon.png")
icon(32).save(web/"favicon.ico",sizes=[(16,16),(32,32)])
