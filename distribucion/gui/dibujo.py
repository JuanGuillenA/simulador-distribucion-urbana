"""Superficies suaves para los controles de Tk."""

from functools import lru_cache

from PIL import Image, ImageDraw


@lru_cache(maxsize=48)
def _esquina(radio: int) -> Image.Image:
    """Máscara de una esquina calculada a 4× para suavizar su contorno."""
    escala = 4
    lado = 2 * radio * escala
    mascara = Image.new("L", (lado, lado))
    ImageDraw.Draw(mascara).ellipse((0, 0, lado - 1, lado - 1), fill=255)
    return mascara.resize((2 * radio, 2 * radio), Image.Resampling.LANCZOS)


def superficie(
    ancho: int, alto: int, radio: int, color: str, borde: str | None = None,
    grosor: int = 1,
) -> Image.Image:
    """Crea un rectángulo con esquinas suaves y un borde interior opcional."""
    radio = min(radio, ancho // 2, alto // 2)
    imagen = Image.new("RGBA", (ancho, alto), borde or color)
    if radio:
        mascara = Image.new("L", imagen.size, 255)
        disco = _esquina(radio)
        for x, destino_x in ((0, 0), (radio, ancho - radio)):
            for y, destino_y in ((0, 0), (radio, alto - radio)):
                esquina = disco.crop((x, y, x + radio, y + radio))
                mascara.paste(esquina, (destino_x, destino_y))
        imagen.putalpha(mascara)
    if borde and ancho > 2 * grosor and alto > 2 * grosor:
        imagen.alpha_composite(
            superficie(ancho - 2 * grosor, alto - 2 * grosor, max(0, radio - grosor), color),
            (grosor, grosor),
        )
    return imagen
