"""Catalog-backed editorial plans shared by the reel and carousel pipelines."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

ANGLES = ("experience", "checklist", "access", "budget")


def local_day():
    return datetime.now(ZoneInfo("America/Santo_Domingo")).date()


# Jarabacoa remains in relocation. Ocoa's replacement PDF and reply path
# were restored Dec 24; retain the historic hold for earlier receipt replays.
DAILY_HOLD = {"jarabacoa"}
OCOA_PDF_HOLD_START = date(2026, 12, 22)
OCOA_PDF_RESTORED = date(2026, 12, 24)


def camp_order(priority, history, day=None):
    day = day or local_day()
    if day >= OCOA_PDF_HOLD_START:
        holds = DAILY_HOLD | ({"ocoa"} if day < OCOA_PDF_RESTORED else set())
        priority = [camp for camp in priority if camp not in holds]
    if not priority:
        raise ValueError("No hay destinos habilitados para la publicación diaria")
    # Keep proven destinations in the mix without excluding discovery.
    if day.weekday() in (0, 1, 4):
        preferred = "el-valle" if day.weekday() in (1, 4) else "ocoa"
    else:
        others = [c for c in priority if c not in ("ocoa", "el-valle")] or priority
        preferred = others[day.toordinal() % len(others)]
    last = history[-1].get("campId") if history else None
    start = day.toordinal() % len(priority)
    ordered = list(dict.fromkeys([preferred] + priority[start:] + priority[:start]))
    return [c for c in ordered if c in priority and c != last] + ([last] if last in priority else [])



def editorial_price(camp):
    # Excel Maestro 2026, Campamentos rows 38-41: confirmed own-tent adult
    # reference for El Valle; the catalog shorthand lacks a billing unit.
    # This is not a quote for installed tents or an entire group.
    if camp["id"] == "el-valle":
        return "RD$700 por adulto por noche llevando tu carpa"
    # Maestro 2026 rows 111–112 and the Dec 24 replacement ficha verify
    # camping entry per adult, own equipment; no inferred nightly rate.
    if camp["id"] == "ocoa":
        return "RD$800 por adulto con equipo propio (entrada a camping)"
    return camp["priceNote"]

def content_plan(camp, history=(), day=None):
    day = day or local_day()
    previous = [r.get("contentAngle") for r in history
                if str(r.get("campId", "")).replace("ñ", "n") == camp["id"].replace("ñ", "n")]
    highlights = list(dict.fromkeys(camp.get("highlights", [])))
    first = highlights[0] if highlights else "Camping en la naturaleza"
    second = highlights[1] if len(highlights) > 1 else camp["location"]
    access = next((h for h in highlights if "4x4" in h.lower()), None)
    eligible = [a for a in ANGLES if a != "access" or access]
    recent_global=[r.get('contentAngle') for r in history[-3:]]
    preferred=[a for a in eligible if a not in recent_global and a not in previous[-2:]]
    rotation=eligible[day.toordinal()%len(eligible):]+eligible[:day.toordinal()%len(eligible)]
    angle=next((a for a in rotation if a in preferred), next((a for a in rotation if not history or a!=history[-1].get('contentAngle')),rotation[0]))
    name, price = camp["name"], editorial_price(camp)
    hooks = {
        "budget": f"Camping en {name}: ¿cuánto cuesta?",
        "experience": f"Así es acampar en {name}.",
        "access": f"Camping en {name}: ¿necesitas 4x4?",
        "checklist": f"Antes de acampar en {name}, mira esto.",
    }
    # Hook families rotate globally; prices stay in the informative scene, not every cover.
    hook_sets={
      'experience':[f'Vámonos de camping a {name}',f'Tu próxima escapada: {name}',f'Desconecta y acampa en {name}'],
      'budget':[f'Prepara tu camping en {name}',f'Acampar en {name}: haz tu plan',f'Tu plan para acampar en {name}'],
      'access':[f'El camino para acampar en {name}',f'Antes de salir hacia {name}',f'Cómo llegar a tu camping en {name}'],
      'checklist':[f'Antes de acampar en {name}',f'¿Listo para acampar en {name}?',f'Planea tu escapada a {name}'],
    }
    hooks[angle]=hook_sets[angle][len(history)%3]
    detail = access if angle == "access" else first
    cta = "Comenta INFO y te enviamos la ficha de este campamento por DM."
    segments = [hooks[angle], f"En {camp['location']}: {detail.lower()}.",
                f"La tarifa de referencia es {price}.",
                f"También encontrarás: {second.lower()}.",
                "La tarifa final, las condiciones y la disponibilidad requieren confirmación.", cta]
    titles = [[hooks[angle], camp["location"]], [name, detail],
              [price, "Tarifa de referencia"], [second, name],
              ["ANTES DE RESERVAR", "Disponibilidad y condiciones por confirmar"],
              ["COMENTA INFO", "Recibe la ficha por DM"]]
    if angle == 'budget':
        segments[1], segments[2] = segments[2], segments[1]
        titles[1], titles[2] = titles[2], titles[1]
    elif angle == 'checklist':
        facts = [h for h in highlights if any(word in h.lower() for word in ('restaurante', '4x4', 'incluye'))]
        fact = facts[0] if facts else first
        segments[1] = f'En {name}, ten presente: {fact.lower()}.'
        titles[1] = ['PLANIFICA TU VISITA', fact]
    caption = (f"🏕️ {hooks[angle]}\n📍 {camp['location']}\n💰 {price}\n\n"
               f"• {detail}\n• {second}\n\n"
               f"Tarifa final, condiciones y disponibilidad por confirmar.\n{cta}\n\n"
               "#CampeachRD #CampingRD #RepublicaDominicana")
    return {"contentAngle": angle, "hook": hooks[angle], "segments": segments,
            "titles": titles, "caption": caption, "strategyVersion": "2026-10-31-clear-cards"}
