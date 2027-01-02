"""Editorial layout for actual campground photos; never upscales the crop."""
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageOps, ImageDraw, ImageFont

SIZE = (1080, 1350)
INK, CREAM, MINT = '#11332c', '#f4f1e8', '#c7f6df'

# Only specific, sourced features; no inference from generic catalogue tags.
KNOWN = {
    'monsenor': ('Frente a la Presa de Rincón', ((0, 'Camping'), (1, 'Kayak'), (2, 'Presa'))),
    'villa-altagracia': ('Una escapada junto al río', ((0, 'Camping'), (None, 'Cabaña'), (None, 'Piscina'))),
    'santiago': ('Una noche frente a la presa', ((0, 'Camping'), (None, 'Piscina'), (None, 'Glamping'))),
    'el-valle': ('Acampa frente al mar', ((0, 'Camping'), (None, 'Baños'), (None, 'Restaurante'))),
    'ocoa': ('Entre río y fogón', ((None, 'Baños'), (None, 'Fogón'), (None, 'Río'))),
}
CTA = 'Comenta INFO y te enviamos la ficha por DM.'

def exact_crop(photo):
    photo = ImageOps.exif_transpose(photo).convert('RGB')
    if photo.width < SIZE[0] or photo.height < SIZE[1]:
        raise ValueError('El recorte 4:5 requeriría ampliación')
    return ImageOps.fit(photo, SIZE, Image.Resampling.LANCZOS)

def editorial(camp, name, location):
    hook, icons = KNOWN.get(camp, ('Un plan para acampar', ()))
    detail = {
        'monsenor': 'Acampa frente a la Presa de Rincón en Cañabón, Bonao. Consulta las opciones de kayak y confirma condiciones antes de viajar. ',
        'villa-altagracia': 'Elige entre acampar o alojarte en una cabaña. La piscina se alimenta del río; lleva tus alimentos. Confirma disponibilidad y condiciones antes de viajar. ',
        'santiago': ('En la Presa de Taveras hay piscina panorámica, hamacas y baños compartidos para camping. '
                     'También hay opciones de glamping y restaurante con costo adicional. '
                     'Confirma modalidad, tarifa final y disponibilidad con Campeach antes de viajar. '),
        'ocoa': ('Acampa en la montaña de Rancho Arriba. Hay río y cascada cercanos, baños compartidos, fogón y parrilla. '
                 'Lleva tus alimentos, bebidas, carpa y lo necesario para cocinar; no se venden comidas ni bebidas. '
                 'Confirma modalidad, tarifa final y disponibilidad con Campeach antes de viajar. '),
        'el-valle': ('Acampa frente a la playa. Hay baños y duchas, y restaurante con costo adicional. '
                     'Si reservas una carpa instalada, lleva tus sábanas, almohadas y toallas. '
                     'Confirma condiciones, disponibilidad y tarifa final con Campeach antes de viajar. '),
    }.get(camp, '')
    if camp == 'santiago':
        name, location = 'Santiago', 'Presa de Taveras, Santiago'
    if camp == 'el-valle':
        name, location = 'Playa El Valle', 'El Valle, Samaná'
    if camp == 'ocoa':
        name, location = 'Ocoa', 'Rancho Arriba, San José de Ocoa'

    return dict(name=name, location=location, hook=hook, icons=icons,
                caption=f'🏕️ {hook}: {name}.\n📍 {location}\n\n{detail}Guarda la idea para tu próxima escapada. '
                        f'{CTA}\n\n#CampeachRD #CampingRD #RepublicaDominicana')

@lru_cache
def font(size, serif=False):
    style = 'Serif' if serif else 'Sans'
    file = f'Liberation{style}-Bold.ttf'
    for base in ('liberation', 'liberation2'):
        path = Path('/usr/share/fonts/truetype') / base / file
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.truetype(f'DejaVu{style}-Bold.ttf', size)

@lru_cache
def icons():
    strip = Image.open(Path(__file__).with_name('carousel-icons.png')).convert('RGBA')
    strip.thumbnail((1200, 650))
    bbox = strip.getchannel('A').point(lambda p: 255 if p > 35 else 0).getbbox()
    strip = strip.crop(bbox)
    out = []
    for i in range(3):
        piece = strip.crop((round(strip.width*i/3), 0, round(strip.width*(i+1)/3), strip.height))
        piece = piece.crop(piece.getchannel('A').point(lambda p: 255 if p > 35 else 0).getbbox())
        piece.thumbnail((82, 66), Image.Resampling.LANCZOS)
        out.append(piece)
    return out

def fitted(draw, p, text, size, color, serif=False):
    while size > 24 and draw.textlength(text, font=font(size, serif)) > 928:
        size -= 2
    if draw.textlength(text, font=font(size, serif)) > 928:
        raise ValueError('Texto editorial no cabe en el área segura')
    draw.text(p, text, font=font(size, serif), fill=color, anchor='lt')

def render_slide(image, plan, i, scene=None):
    if image.size != SIZE or not 1 <= i <= 4:
        raise ValueError('Lámina inválida')
    if i == 1:
        result = image.convert('RGBA')
        overlay = Image.new('RGBA', SIZE)
        d = ImageDraw.Draw(overlay)
        for y in range(565, 1070):
            d.line((0, y, 1080, y), fill=(12, 37, 31, int(244*((y-565)/505)**1.35)))
        result = Image.alpha_composite(result, overlay)
        d = ImageDraw.Draw(result)
        d.rounded_rectangle((64, 62, 370, 133), radius=35, fill=INK)
        fitted(d, (90, 84), 'CAMPEACH RD', 31, CREAM)
        d.rounded_rectangle((880, 62, 1016, 133), radius=35, fill=INK)
        d.text((948, 98), '01 / 04', anchor='mm', font=font(26), fill=CREAM)
        fitted(d, (68, 788), plan['location'].upper(), 34, MINT)
        fitted(d, (68, 836), plan['name'], 108, CREAM, True)
        fitted(d, (70, 980), plan['hook'], 41, CREAM)
        d.rectangle((0, 1070, 1080, 1350), fill=INK)
        d.line((68, 1090, 1012, 1090), fill=MINT, width=2)
        if plan['icons']:
            for j, (icon_id, label) in enumerate(plan['icons']):
                x = 232 + 308*j
                if icon_id is None:
                    d.rounded_rectangle((x-115, 1129, x+115, 1201), radius=34, outline=MINT, width=3)
                    d.text((x, 1165), label, fill=CREAM, font=font(30), anchor='mm')
                    continue
                icon = icons()[icon_id]
                result.alpha_composite(icon, (x - icon.width//2, 1125))
                d.text((x, 1223), label, fill=CREAM, font=font(34), anchor='mm')
        fitted(d, (68, 1286 if plan['icons'] else 1176), 'DESLIZA PARA VER EL PLAN', 24 if plan['icons'] else 34, MINT)
        return result.convert('RGB')
    # Mid/final slides keep the original full-bleed crop, not a small photo
    # inset. Lower gradient is purely editorial and preserves actual scenery.
    result=image.convert('RGBA')
    overlay=Image.new('RGBA',SIZE)
    gradient=ImageDraw.Draw(overlay)
    for y in range(600,1350):
        factor=(y-600)/749
        gradient.line((0,y,1080,y),fill=(12,37,31,int(225*factor**1.45)))
    result=Image.alpha_composite(result,overlay)
    d=ImageDraw.Draw(result)
    d.rounded_rectangle((64,62,370,133),radius=35,fill=INK)
    fitted(d,(90,84),'CAMPEACH RD',31,CREAM)
    d.rounded_rectangle((880,62,1016,133),radius=35,fill=INK)
    d.text((948,98),f'{i:02} / 04',anchor='mm',font=font(26),fill=CREAM)
    # A verified source label can name what's visibly present. For sources
    # without an inspected label, use an explicitly generic prompt instead
    # of pretending to recognize the photo or promising amenities.
    generic={2:('PLAN','Haz un plan distinto','Guarda esta idea para tu próxima escapada.'),
             3:('ESCAPADA','Baja el ritmo','Date un espacio para salir de la rutina.'),
             4:('TU PRÓXIMO PLAN','¿Con quién te vas?','Consulta condiciones y disponibilidad.')}
    category,heading,subline=(scene['category'],scene['heading'],scene['subline']) if scene else generic[i]
    cat=f'{i-1:02} · {category}'
    pill_width=min(700,max(210,int(d.textlength(cat,font=font(27)))+56))
    d.rounded_rectangle((68,865,68+pill_width,921),radius=27,fill=INK)
    fitted(d,(92,879),cat,27,MINT)
    fitted(d,(68,943),heading if i!=4 else '¿Con quién te vas?',83,CREAM,True)
    fitted(d,(70,1044),subline,37,CREAM)
    if i==4:
        d.rounded_rectangle((68,1138,1012,1280),radius=28,fill=MINT)
        d.text((540,1186),'COMENTA INFO',anchor='mm',font=font(46),fill=INK)
        d.text((540,1243),'y te enviamos la ficha por DM.',anchor='mm',font=font(30),fill=INK)
    else:
        d.line((68,1162,1012,1162),fill=MINT,width=2)
        fitted(d,(68,1193),f"{plan['name'].upper()} · {plan['location'].upper()}",24,MINT)
        fitted(d,(68,1265),'DESLIZA PARA SEGUIR',26,CREAM)
    return result.convert('RGB')
