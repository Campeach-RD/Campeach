"""Catalog-backed scripts with global, persistent repetition checks."""
import hashlib
import re
import unicodedata
from content_strategy import editorial_price

VERSION = '2026-12-05-varied-storytelling'
WINDOW = 30
OPENINGS = (
    '¿Qué necesitas saber antes de acampar en {name}?',
    'Un destino para tu lista: {name}.',
    'Hoy ponemos el mapa sobre {name}.',
    'Tu grupo quiere acampar. ¿Les propones {name}?',
    'Mira esta opción de camping en {location}.',
    'Antes de empacar, conoce el campamento de {name}.',
    '¿Por dónde empezar a planear una noche en {name}?',
    'Guarda este nombre para tu próximo camping: {name}.',
    'Vamos a revisar qué ofrece {name} para acampar.',
    'El próximo destino de tu grupo podría ser {name}.',
    'Si estás comparando campamentos, apunta {name}.',
    'Hablemos de una escapada a {location}.',
    '¿Ya habías considerado acampar en {name}?',
    'Una noche fuera de casa empieza con un buen plan: {name}.',
    'Esta vez nos detenemos en {name}.',
    'Hay un campamento en {location} que puedes conocer.',
    '¿Buscas dónde llevar tu casa de campaña? Revisa {name}.',
    'Del chat del grupo al plan: camping en {name}.',
    'La pregunta de hoy: ¿te encaja un camping en {name}?',
    'No elijas campamento sin conocer sus condiciones. Veamos {name}.',
    'Para quienes disfrutan acampar, hoy toca {name}.',
    'Pongamos en orden una visita a {name}.',
    'Elige tu próxima parada con estos datos de {name}.',
    '¿Con quién compartirías una escapada a {name}?',
    'Aquí tienes otra forma de conocer {location}: acampando.',
    'Tenemos una opción para la conversación: {name}.',
    'Tu próxima búsqueda de camping puede empezar por {name}.',
    'En el mapa de campamentos de hoy aparece {name}.',
    'Haz una pausa y conoce esta opción en {location}.',
    '¿Qué ofrece {name} para una salida de camping?',
    'Toca decidir destino. Te presentamos {name}.',
    'Prepara tus preguntas: vamos a conocer {name}.',
    'Un plan de camping se construye con datos. Estos son de {name}.',
    'Antes de organizar el fin de semana, revisa {name}.',
    '¿Vale la pena incluir {name} entre tus opciones? Veamos.',
    'Si tu próxima salida incluye acampar, conoce {name}.',
    'Hoy la idea es sencilla: explorar la opción de {name}.',
    'Primero el destino, después el equipaje. Hoy: {name}.',
    'Anota esta alternativa para salir a acampar: {name}.',
    '¿Cuál será la próxima parada? Podemos empezar por {name}.',
)
DETAILS = (
    'La propuesta del lugar: {fact}.', 'Para ubicarte: {fact}.',
    'Un dato para elegir: {fact}.', 'En su ficha figura: {fact}.',
    'Esto es parte de la experiencia: {fact}.', 'Ten presente este detalle: {fact}.',
    'El punto de partida es este: {fact}.', 'Para tu plan, cuenta con este dato: {fact}.',
    'Entre sus características: {fact}.', 'Conviene saberlo antes: {fact}.',
    'Al comparar destinos, considera esto: {fact}.', 'La ficha describe lo siguiente: {fact}.',
    'Esto puede ayudarte a decidir: {fact}.',
)
PRICES = (
    'La referencia publicada: {price}.', 'Para calcular tu presupuesto: {price}.',
    'Anota la tarifa de referencia: {price}.', 'Sobre el costo, la ficha indica: {price}.',
    'El precio anunciado es: {price}.', 'La referencia para organizar tus gastos: {price}.',
    'Como punto de partida para cotizar: {price}.', 'Al organizar los gastos: {price}.',
    'La tarifa que puedes consultar: {price}.', 'Para ponerle números al plan: {price}.',
    'Revisa esta referencia de precio: {price}.',
)
EXTRAS = (
    'También aparece en la ficha: {fact}.', 'Hay otro detalle: {fact}.',
    'Suma esto a tu comparación: {fact}.', 'Otro punto del lugar: {fact}.',
    'La información incluye además: {fact}.', 'Y para completar la idea: {fact}.',
    'No pases por alto: {fact}.', 'Mira también esta característica: {fact}.',
    'El campamento señala además: {fact}.', 'Entre los datos que conviene revisar: {fact}.',
    'Esto completa la descripción: {fact}.', 'Otro dato para tu grupo: {fact}.',
    'La ficha añade este punto: {fact}.', 'Para conocerlo mejor: {fact}.',
    'Añade este detalle al plan: {fact}.', 'También puedes consultar: {fact}.',
    'Fíjate en esta otra característica: {fact}.',
)
CONDITIONS = (
    'Confirma disponibilidad, condiciones y tarifa final antes de reservar.',
    'Antes de decidir, verifica tarifa final, condiciones y disponibilidad.',
    'Consulta las condiciones, la disponibilidad y el precio final.',
    'Cierra el plan confirmando disponibilidad, tarifa final y condiciones.',
    'Verifica disponibilidad y condiciones; confirma también la tarifa final.',
    'Revisa el precio final, la disponibilidad y las condiciones de reserva.',
    'Para reservar, confirma las condiciones, la tarifa final y la disponibilidad.',
    'El siguiente paso: confirmar disponibilidad, condiciones y precio final.',
    'Comprueba la tarifa final y las condiciones, además de la disponibilidad.',
    'Pregunta por disponibilidad y valida las condiciones y la tarifa final.',
    'Consulta disponibilidad; revisa también tarifa final y condiciones.',
)
CLOSINGS = (
    '¿Lo añadimos a tu lista? Comenta INFO para recibir la ficha por mensaje.',
    'Comenta INFO y conoce los detalles del campamento por mensaje directo.',
    '¿Te interesa este destino? Escribe INFO en comentarios y te enviamos su ficha.',
    'Lleva el plan a tu grupo: comenta INFO y recibe la ficha por mensaje.',
    'Para revisar toda la información, comenta INFO y te mandamos la ficha.',
    '¿Quieres organizar la visita? Deja INFO y recibe los detalles por mensaje.',
    'Pide la ficha comentando INFO; te la enviamos por mensaje directo.',
    '¿Este lugar encaja con tu plan? Comenta INFO para conocer su ficha.',
    'Conoce el campamento antes de decidir: comenta INFO y recibe su ficha.',
    'Tu siguiente paso: comenta INFO y revisa la ficha por mensaje.',
    'Si quieres consultar el lugar, deja INFO y te compartimos su ficha.',
    'Comenta INFO y recibe por mensaje la ficha para preparar tu salida.',
    '¿A quién invitarías? Comenta INFO y te enviamos la ficha del lugar.',
)


def normalize(text):
    text = unicodedata.normalize('NFKD', text.casefold())
    return ' '.join(re.findall(r'[a-z0-9]+', text))


def fingerprint(segments):
    return hashlib.sha256(normalize(' '.join(segments)).encode()).hexdigest()


def _choose(bank, key, history, values, normalized_history):
    scored = []
    for index, template in enumerate(bank):
        phrase = normalize(template.split('{')[0])
        uses = []
        for position, row in enumerate(history):
            variants = row.get('voiceoverVariants') or {}
            # Recognize published wording even before variant IDs were recorded.
            old_text = normalized_history[position]
            if variants.get(key) == index or (phrase and phrase in old_text):
                uses.append(position)
        recent = any(i >= len(history) - WINDOW for i in uses)
        scored.append(((recent, len(uses), max(uses, default=-1), index), index))
    index = min(scored)[1]
    return index, bank[index].format(**values)


def storytelling_plan(camp, plan, history=()):
    history = list(history)
    normalized_history = [normalize(row.get('voiceoverText', '')) for row in history]
    # Rotate the actual catalog details as well as wording. Keep access and
    # checklist facts tied to their editorial angle; never invent an experience.
    facts = list(dict.fromkeys(h.rstrip('.') for h in camp.get('highlights', [])
                              if len(h) <= 90))
    def rank(fact):
        uses = [i for i, text in enumerate(normalized_history) if normalize(fact) in text]
        return (len(uses), max(uses, default=-1), facts.index(fact))
    detail_scene = 2 if plan['contentAngle'] == 'budget' else 1
    if facts and plan['contentAngle'] in ('experience', 'budget'):
        plan['titles'][detail_scene][1] = min(facts, key=rank)
    detail = plan['titles'][detail_scene][1].rstrip('.')
    extras = [fact for fact in facts if normalize(fact) != normalize(detail)]
    if extras:
        plan['titles'][3][0] = min(extras, key=rank)
    values = {'name': camp['name'], 'location': camp['location'],
              'price': editorial_price(camp).rstrip('.')}
    selected, texts = {}, []
    for key, bank in [('opening', OPENINGS), ('detail', DETAILS), ('price', PRICES),
                      ('extra', EXTRAS), ('conditions', CONDITIONS), ('closing', CLOSINGS)]:
        if key == 'detail':
            scene = 2 if plan['contentAngle'] == 'budget' else 1
            values['fact'] = plan['titles'][scene][1].rstrip('.')
        elif key == 'extra':
            values['fact'] = plan['titles'][3][0].rstrip('.')
        selected[key], text = _choose(bank, key, history, values, normalized_history)
        texts.append(text)
    if plan['contentAngle'] == 'budget':
        texts[1], texts[2] = texts[2], texts[1]
    compact = list(texts)
    for scene in (1, 2, 3):
        compact[scene] = compact[scene].split(': ', 1)[-1]
    signature = lambda variants: tuple(variants[k] for k in sorted(variants))
    previous = {signature(r['voiceoverVariants']) for r in history if r.get('voiceoverVariants')}
    previous_texts = {value for row in history for value in row.get('voiceoverFingerprints', [])}
    def repeated(variants):
        return (signature(variants) in previous or fingerprint(texts) in previous_texts
                or fingerprint(compact) in previous_texts)
    if repeated(selected):
        for offset in range(1, len(CLOSINGS)):
            index = (selected['closing'] + offset) % len(CLOSINGS)
            candidate = dict(selected, closing=index)
            texts[5] = compact[5] = CLOSINGS[index].format(**values)
            if not repeated(candidate):
                selected = candidate
                break
        else:
            raise RuntimeError('Narration combinations exhausted; add new editorial writing')
    return {'segments': texts, 'compactSegments': compact, 'variants': selected,
            'version': VERSION, 'fingerprint': fingerprint(texts),
            'fingerprints': list(dict.fromkeys((fingerprint(texts), fingerprint(compact))))}


def storytelling_segments(camp, plan, compact=False, history=()):
    story = plan.get('voiceover') or storytelling_plan(camp, plan, history)
    return list(story['compactSegments' if compact else 'segments'])
