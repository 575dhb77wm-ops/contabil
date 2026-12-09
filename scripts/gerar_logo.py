"""
Gera o logo do Facilite Contábil — design profissional contábil.

Inspirado em logos do segmento (anel aberto em "C" + spark), mas
mantendo a identidade verde da marca e o "C" do Facilite Contábil
em destaque em BRANCO.

Características:
  - Anel aberto verde-escuro formando o "C" externo
  - "C" branco grande no centro (destaque)
  - Pequena estrela/spark no canto superior direito
  - Fundo com gradiente radial
  - gera assets/logo.ico (multi-tamanho: 16, 32, 48, 64, 128, 256)
  - gera assets/logo.png (256x256) para uso no app
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# ── Paleta verde Facilite Contábil ────────────────────────────────────────
VERDE_FUNDO    = (14,  62,  38)   # #0e3e26 — base escuro
VERDE_CENTRO   = (22, 105,  58)   # #16693a — destaque vibrante
VERDE_BORDA    = (6,   38,  20)   # #062614 — borda
VERDE_CLARO    = (110, 220, 130)  # #6edc82 — barras do gráfico
VERDE_ESCURO   = (8,   80,  40)   # sombra das barras
BRANCO         = (255, 255, 255)
BRANCO_ESPEC   = (255, 255, 255, 180)


# ────────────────────────────────────────────────────────────────────────
# Fontes
# ────────────────────────────────────────────────────────────────────────

def _tenta_carregar_font(tamanho: int) -> ImageFont.FreeTypeFont:
    candidatos = [
        r"C:\Windows\Fonts\SegUIB.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\SegUI Semibold.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        r"C:\Windows\Fonts\gadugi\b.ttf",
    ]
    for caminho in candidatos:
        if Path(caminho).exists():
            try:
                return ImageFont.truetype(caminho, tamanho)
            except OSError:
                continue
    return ImageFont.load_default()


# ────────────────────────────────────────────────────────────────────────
# Primitivas geométricas
# ────────────────────────────────────────────────────────────────────────

def _arco_espessura(
    img: Image.Image,
    cx: float, cy: float,
    raio_externo: float, raio_interno: float,
    angulo_inicio: float, angulo_fim: float,
    cor: tuple[int, int, int, int],
    passos: int = 64,
) -> None:
    """Desenha um arco (anel) entre dois ângulos, em graus. 0° = direita, cresce CCW."""
    draw = ImageDraw.Draw(img)
    pts: list[tuple[float, float]] = []
    for i in range(passos + 1):
        t = i / passos
        ang = math.radians(angulo_inicio + (angulo_fim - angulo_inicio) * t)
        pts.append((cx + raio_externo * math.cos(ang), cy + raio_externo * math.sin(ang)))
    for i in range(passos, -1, -1):
        t = i / passos
        ang = math.radians(angulo_inicio + (angulo_fim - angulo_inicio) * t)
        pts.append((cx + raio_interno * math.cos(ang), cy + raio_interno * math.sin(ang)))
    draw.polygon(pts, fill=cor)


def _desenhar_barra(
    img: Image.Image,
    x0: float, y0: float, x1: float, y1: float,
    cor: tuple[int, int, int, int],
) -> None:
    """Desenha uma barra com leve gradiente vertical (topo claro → base escura)."""
    draw = ImageDraw.Draw(img)
    draw.rectangle([x0, y0, x1, y1], fill=cor)
    if y1 - y0 > 4:
        top_color = tuple(min(255, c + 25) for c in cor[:3]) + (180,)
        draw.rectangle([x0, y0, x1, y0 + (y1 - y0) * 0.35], fill=top_color)
        base_color = tuple(max(0, c - 30) for c in cor[:3]) + (160,)
        draw.rectangle([x0, y1 - (y1 - y0) * 0.25, x1, y1], fill=base_color)


def _estrela_4_pontas(
    draw: ImageDraw.Draw,
    cx: float, cy: float,
    raio: float,
    cor: tuple[int, int, int, int],
) -> None:
    """Desenha uma estrela de 4 pontas (spark) com núcleo brilhante."""
    pts = [
        (cx, cy - raio),
        (cx + raio * 0.25, cy),
        (cx + raio, cy),
        (cx + raio * 0.25, cy + raio * 0.25),
        (cx, cy + raio),
        (cx - raio * 0.25, cy + raio * 0.25),
        (cx - raio, cy),
        (cx - raio * 0.25, cy - raio * 0.25),
    ]
    draw.polygon(pts, fill=cor)
    if raio > 4:
        draw.ellipse(
            [cx - raio * 0.15, cy - raio * 0.15, cx + raio * 0.15, cy + raio * 0.15],
            fill=BRANCO_ESPEC,
        )


# ────────────────────────────────────────────────────────────────────────
# Logo principal
# ────────────────────────────────────────────────────────────────────────

def gerar_logo(tamanho: int) -> Image.Image:
    img = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx = cy = tamanho / 2
    R  = tamanho / 2

    # ── 1) Fundo: círculo com gradiente radial ────────────────────────────
    pad  = max(2, tamanho // 64)
    bbox = (pad, pad, tamanho - pad - 1, tamanho - pad - 1)
    draw.ellipse(bbox, fill=VERDE_BORDA + (255,))

    rx, ry = (bbox[2] - bbox[0]) / 2, (bbox[3] - bbox[1]) / 2
    r_max  = max(rx, ry)
    passos = max(28, tamanho // 6)
    for i in range(passos, -1, -1):
        t   = i / passos
        t2  = t ** 0.7
        cor = tuple(int(a * t2 + b * (1 - t2)) for a, b in zip(VERDE_CENTRO, VERDE_FUNDO))
        ri  = int(cx - rx * t)
        rs  = int(cx + rx * t)
        bi  = int(cy - ry * t)
        bs  = int(cy + ry * t)
        draw.ellipse([ri, bi, rs, bs], fill=cor + (255,))

    # ── 2) Anel aberto (forma o "C") ──────────────────────────────────────
    r_ext = R * 0.94
    r_int = R * 0.74
    _arco_espessura(
        img, cx, cy, r_ext, r_int,
        angulo_inicio=-50, angulo_fim=230,
        cor=VERDE_BORDA + (255,),
    )
    _arco_espessura(
        img, cx, cy, r_ext * 0.96, r_int * 1.06,
        angulo_inicio=-48, angulo_fim=228,
        cor=VERDE_CENTRO + (255,),
    )

    # ── 3) "C" branco em destaque no centro ───────────────────────────────
    # Sombra suave atrás do C
    font_sz = int(R * 1.20)
    font    = _tenta_carregar_font(font_sz)
    tb      = draw.textbbox((0, 0), "C", font=font)
    tw, th_ = tb[2] - tb[0], tb[3] - tb[1]
    tx = int(cx - tw / 2 - tb[0])
    ty = int(cy - th_ / 2 - tb[1] - max(1, int(R * 0.03)))

    # camadas de sombra progressiva
    shadow_layer = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    for offset in range(max(2, int(R * 0.06)), 0, -1):
        a = int(110 * offset / max(2, int(R * 0.06)))
        sdraw.text((tx + offset, ty + offset), "C", font=font, fill=(0, 0, 0, a))
    img = Image.alpha_composite(img, shadow_layer)

    # "C" branco principal
    draw = ImageDraw.Draw(img)
    draw.text((tx, ty), "C", font=font, fill=BRANCO + (255,))

    # ── 6) Pequena estrela / spark no canto superior direito ──────────────
    spark_layer = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spark_layer)
    _estrela_4_pontas(
        sd,
        cx=R * 0.78, cy=R * 0.22,
        raio=R * 0.10,
        cor=VERDE_CLARO + (240,),
    )
    img = Image.alpha_composite(img, spark_layer)

    # ── 7) Brilho diagonal sutil no canto superior esquerdo ──────────────
    shine = Image.new("L", (tamanho, tamanho), 0)
    sh = ImageDraw.Draw(shine)
    m = tamanho // 5
    for y in range(tamanho // 2):
        for x in range(tamanho // 2):
            d = math.sqrt((x - m) ** 2 + (y - m) ** 2)
            max_d = tamanho // 2
            a = int(35 * max(0, 1 - d / max_d))
            cur = shine.getpixel((x, y))
            if a > cur:
                shine.putpixel((x, y), a)
    sh_img = Image.new("RGBA", (tamanho, tamanho), (255, 255, 255, 0))
    sh_img.putalpha(shine)
    img = Image.alpha_composite(img, sh_img)

    return img


# ────────────────────────────────────────────────────────────────────────
# Geração de arquivos
# ────────────────────────────────────────────────────────────────────────

def main():
    assets = Path(__file__).parent.parent / "assets"
    assets.mkdir(exist_ok=True)

    png = gerar_logo(256)
    png.save(assets / "logo.png", "PNG")
    print(f"✓ {assets / 'logo.png'}")

    tamanhos = [16, 32, 48, 64, 128, 256]
    icones   = [gerar_logo(t) for t in tamanhos]
    icones[0].save(
        assets / "logo.ico",
        format="ICO",
        sizes=[(t, t) for t in tamanhos],
        append_images=icones[1:],
    )
    print(f"✓ {assets / 'logo.ico'} (multi-tamanho: {tamanhos})")


if __name__ == "__main__":
    main()
