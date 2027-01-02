"""Only human/Dot visually inspected Drive originals are labelled here.
Unknown IDs intentionally get generic copy; never infer amenities from filenames.
The source folder and destination were verified separately read-only.
"""
from content_receipts import canonical_camp

SCENES = {
    "1Yhrxp2dv6uow03yYVX2rBbdXfS-1HECq": {
        "camp": "el-valle",
        "group": "agua",
        "category": "AGUA",
        "heading": "Un baño entre verdes",
        "subline": "Agua y vegetación en un entorno natural."
    },
    "1FM3R-QrUDV_7ya6vi7BNKmvuhQwYPZ9U": {
        "camp": "el-valle",
        "group": "costa",
        "category": "COSTA",
        "heading": "La costa en calma",
        "subline": "Una embarcación sobre la arena y el mar al fondo."
    },
    "1Xydcajq_txigAm8MMeYMz5ZN2MBe1ebj": {
        "camp": "el-valle",
        "group": "camping-playa",
        "category": "CAMPING",
        "heading": "Tu carpa frente al mar",
        "subline": "Arena abierta y la costa como paisaje."
    },
    "1Ciy_Nj93XkyHZlxxN_3IqUSTM4Bz0yfJ": {
        "camp": "el-valle",
        "group": "camping-playa",
        "category": "CAMPING",
        "heading": "Tu carpa frente al mar",
        "subline": "Arena abierta y la costa como paisaje."
    },
    "1G7GOzdHqLiskTh7Cw7jgJMZFxLvwHY03": {
        "camp": "ocoa",
        "group": "cascada",
        "category": "CASCADA",
        "heading": "Agua entre las rocas",
        "subline": "La cascada y la vegetación dibujan el paisaje."
    },
    "1G6rAsylL1MmCTc7NFsAwnoeDGz8THX4S": {
        "camp": "ocoa",
        "group": "cascada",
        "category": "CASCADA",
        "heading": "Agua entre las rocas",
        "subline": "La cascada y la vegetación dibujan el paisaje."
    },
    "1GaDHp_oFvVJUa93SmpO3aU3q4fjcoUAq": {
        "camp": "ocoa",
        "group": "sendero",
        "category": "NATURALEZA",
        "heading": "El camino entre verdes",
        "subline": "Rocas y vegetación acompañan el recorrido."
    },
    "1GJBBL_xV4Q96TJGLk7GWo-RhmnK1AaV1": {
        "camp": "ocoa",
        "group": "sendero",
        "category": "NATURALEZA",
        "heading": "El camino entre verdes",
        "subline": "Rocas y vegetación acompañan el recorrido."
    },
    "1UHCMSbVl6B7Ds0QWFO4WL4Jqw-dAYc1s": {
        "camp": "santiago",
        "group": "piscina",
        "category": "PISCINA",
        "heading": "Un chapuzón con vista",
        "subline": "Piscina panorámica frente a la presa."
    },
    "12qt-dYQs4fTY_au4jwsW-CxlKw5QR7kp": {
        "camp": "santiago",
        "group": "piscina",
        "category": "PISCINA",
        "heading": "Un chapuzón con vista",
        "subline": "Piscina panorámica frente a la presa."
    },
    "1P-M06WK7uR9U2ZT8o-xhOIsgHyzCIaAm": {
        "camp": "santiago",
        "group": "piscina",
        "category": "PISCINA",
        "heading": "Un chapuzón con vista",
        "subline": "Piscina panorámica frente a la presa."
    },
    "1tRlIIPUYU1SQIJHYV3j_WS7V1Ne8vGfT": {
        "camp": "santiago",
        "group": "piscina",
        "category": "PISCINA",
        "heading": "Un chapuzón con vista",
        "subline": "Piscina panorámica frente a la presa."
    },
    "1Hx3g7iyjDS75WMNhMrqPVdvrvcPN7FI8": {
        "camp": "monsenor",
        "group": "kayak",
        "category": "KAYAK",
        "heading": "Rema entre verdes",
        "subline": "El agua y la vegetación rodean el paseo."
    },
    "1wISRAG2G8wMPjsqU7VhlnvgibGY0I8Cz": {
        "camp": "monsenor",
        "group": "hamaca",
        "category": "HAMACAS",
        "heading": "Una pausa en hamaca",
        "subline": "Sombra natural y la presa al fondo."
    },
    "1iRxF7sx5f6qaILy_VClzLBsuUpz9Jezk": {
        "camp": "monsenor",
        "group": "hamaca",
        "category": "HAMACAS",
        "heading": "Una pausa en hamaca",
        "subline": "Sombra natural y la presa al fondo."
    },
    "1RRqfZzZgdaV78XdVMGgq0CjKRaiB65Ek": {
        "camp": "monsenor",
        "group": "bosque",
        "category": "NATURALEZA",
        "heading": "Un rincón entre árboles",
        "subline": "Verde alrededor del lugar y espacio al aire libre."
    },
    "1TQYbitq9zncJENEmSMCFL9GqQ_4oPvAy": {
        "camp": "villa-altagracia",
        "group": "cabana",
        "category": "CABAÑA",
        "heading": "Una cabaña entre árboles",
        "subline": "Madera y verde alrededor del lugar."
    },
    "1MhqJgB7wGduD49lIvJK3HySogyPoaMEQ": {
        "camp": "villa-altagracia",
        "group": "pabellon",
        "category": "ÁREA TECHADA",
        "heading": "Un espacio bajo techo",
        "subline": "Área cubierta rodeada de naturaleza."
    },
    "1hwGqVhRnNWuu-1Em2R7Fy4aqYqk99gSx": {
        "camp": "villa-altagracia",
        "group": "pabellon",
        "category": "ÁREA TECHADA",
        "heading": "Un espacio bajo techo",
        "subline": "Área cubierta rodeada de naturaleza."
    },
    "1QmEMr-FmRvOzDVfWOb7uWGq8_9X8DZtf": {
        "camp": "villa-altagracia",
        "group": "pabellon",
        "category": "ÁREA TECHADA",
        "heading": "Un espacio bajo techo",
        "subline": "Área cubierta rodeada de naturaleza."
    },
    "1LIJYRyGU3-jKGOjnEt6cVMOsrWou7FWO": {
        "camp": "villa-altagracia",
        "group": "cabana",
        "category": "CABAÑA",
        "heading": "Una cabaña entre árboles",
        "subline": "Madera y verde alrededor del lugar."
    },
    "1sTtVA55s5wZ0kJTys7VJoM2Ba0QXKwzB": {
        "camp": "villa-altagracia",
        "group": "camping",
        "category": "CAMPING",
        "heading": "Tu carpa, tu espacio",
        "subline": "Despierta entre árboles, lejos del ruido."
    },
    "1ozqqwtFunt1a9qXN5QjeyXe7E9_O8gAJ": {
        "camp": "villa-altagracia",
        "group": "columpio",
        "category": "NATURALEZA",
        "heading": "Baja el ritmo",
        "subline": "Un columpio, aire fresco y naturaleza."
    },
    "1WuDCoBtLT-s23xpitR9i98F6RFfIyLpB": {
        "camp": "villa-altagracia",
        "group": "fogon",
        "category": "FOGÓN",
        "heading": "Un fogón para compartir",
        "subline": "Un rincón cubierto para reunir al grupo."
    },
    "1UReaAYm8r2i2rnge321-4rMIhD1fzo3h": {
        "camp": "villa-altagracia",
        "group": "panel",
        "category": "ENTORNO",
        "heading": "Un rincón diferente",
        "subline": "Un panel de escalada entre los árboles."
    },
    "14uR2mQUIudx4HE1wTH_8oSHFcVpDAMpB": {
        "camp": "villa-altagracia",
        "group": "pabellon",
        "category": "ÁREA TECHADA",
        "heading": "Un espacio bajo techo",
        "subline": "Área cubierta rodeada de naturaleza."
    },
    "1rm65LGR-bBhUJdyGZlcQxRSs1jEDDYS1": {
        "camp": "villa-altagracia",
        "group": "banos",
        "category": "INSTALACIONES",
        "heading": "Un vistazo a los baños",
        "subline": "Conoce otro espacio del campamento."
    },
    "1GCGLWOFx3xHO6IScw97Zyy3QS7sEALwO": {
        "camp": "ocoa",
        "group": "interior",
        "category": "INTERIOR",
        "heading": "Un vistazo al interior",
        "subline": "Detalles de madera; consulta las opciones vigentes."
    },
    "1GM4WKZaLjnRn_QBchnJuiTy7Xi5-p73H": {
        "camp": "ocoa",
        "group": "interior",
        "category": "INTERIOR",
        "heading": "Un vistazo al interior",
        "subline": "Detalles de madera; consulta las opciones vigentes."
    },
    "1GWGqPP45mBdCVd_deimGBAaKS-Y34yvN": {
        "camp": "ocoa",
        "group": "interior",
        "category": "INTERIOR",
        "heading": "Un vistazo al interior",
        "subline": "Detalles de madera; consulta las opciones vigentes."
    },
    "1GczMXVZrFerpdh-JAKHfvtTuIiyILt1t": {
        "camp": "ocoa",
        "group": "banos",
        "category": "BAÑOS",
        "heading": "Un vistazo a los baños",
        "subline": "Instalaciones visibles; confirma las condiciones."
    },
    "1GcHE90dRk8yB0oxK6jnU1qxQq_mTSg5V": {
        "camp": "ocoa",
        "group": "terraza",
        "category": "ÁREA TECHADA",
        "heading": "Una pausa bajo techo",
        "subline": "Mesas de madera junto a la vegetación."
    },
    "1GnMwk0q3f-q1SjQZBUOOyzEfceuNEJLg": {
        "camp": "ocoa",
        "group": "terraza",
        "category": "ÁREA TECHADA",
        "heading": "Una pausa bajo techo",
        "subline": "Mesas de madera junto a la vegetación."
    },
    "1GyMazMAxW4kr2tY9Sc4TVks00Dxg4h8l": {
        "camp": "ocoa",
        "group": "edificio",
        "category": "ENTORNO",
        "heading": "Un rincón en la montaña",
        "subline": "Vegetación y construcción junto a las rocas."
    },
    "1GwfXRWvseFXk_4QsSkXcNpY4yUz9gRXy": {
        "camp": "ocoa",
        "group": "sendero",
        "category": "NATURALEZA",
        "heading": "El camino entre verdes",
        "subline": "Rocas y agua acompañan el recorrido."
    },
    "13SIhuTL8iYSSJPQ7cGRJeMapKW84KcB7": {
        "camp": "santiago",
        "group": "alojamiento",
        "category": "ALOJAMIENTO",
        "heading": "Un vistazo al alojamiento",
        "subline": "Consulta modalidad, tarifa y disponibilidad."
    },
    "1iprZ0lVwJws-YSEFUqJicvx0kcjsDW53": {
        "camp": "santiago",
        "group": "alojamiento",
        "category": "ALOJAMIENTO",
        "heading": "Un vistazo al alojamiento",
        "subline": "Consulta modalidad, tarifa y disponibilidad."
    },
    "1fy7WR4njjZpvBFz6QJz_Lkc1EEqwO9hi": {
        "camp": "santiago",
        "group": "alojamiento",
        "category": "ALOJAMIENTO",
        "heading": "Un vistazo al alojamiento",
        "subline": "Consulta modalidad, tarifa y disponibilidad."
    },
    "1nBp9lhSfGNUO51rynlQB7XXPCPoA9XKD": {
        "camp": "santiago",
        "group": "terraza",
        "category": "VISTA",
        "heading": "Un balcón hacia la presa",
        "subline": "Área cubierta con el paisaje al fondo."
    },
    "1aSZhe8zapdfDhIomAGQrO9k6aq6S9I86": {
        "camp": "santiago",
        "group": "terraza",
        "category": "VISTA",
        "heading": "Una pausa con vista",
        "subline": "Sombra y el paisaje de la presa."
    },
    "1XZBPuou4_VWH91quhIgaZ_m0_Z8JiqJl": {
        "camp": "santiago",
        "group": "jardin",
        "category": "JARDÍN",
        "heading": "Un rincón para bajar el ritmo",
        "subline": "Área verde y sillas mirando a la presa."
    },
    "1EubXewVYY1ZVy9xXwmC0gu8xru5BDvrH": {
        "camp": "santiago",
        "group": "barra",
        "category": "ÁREA TECHADA",
        "heading": "Una pausa bajo techo",
        "subline": "Un mostrador y un espacio cubierto."
    },
    "1QpLDG3Kh0H7o2lTiZKxHy_lYcovqnvOX": {
        "camp": "santiago",
        "group": "mesas",
        "category": "ÁREA DE MESAS",
        "heading": "Una mesa con vista",
        "subline": "Mesas cubiertas con la presa al fondo."
    },
    "1cPFT8-Vd8BQcwGPmDJ-YY5LFjC7t_rbR": {
        "camp": "monsenor",
        "group": "bosque",
        "category": "NATURALEZA",
        "heading": "Entre sombra y árboles",
        "subline": "Un área verde rodeada de naturaleza."
    },
    "1b8-y2XyBEDLCLVf_b5lrAP5B75q8x_zG": {
        "camp": "monsenor",
        "group": "camping",
        "category": "CAMPING",
        "heading": "Tu carpa frente a la presa",
        "subline": "Carpas instaladas junto al paisaje natural."
    },
    "1U8cmMOWkUmQnY5eM6yTDvUfs4t61LqEe": {
        "camp": "monsenor",
        "group": "camping",
        "category": "CAMPING",
        "heading": "Tu carpa frente a la presa",
        "subline": "Carpas instaladas junto al paisaje natural."
    },
    "1pBdckmm_xVfiWHhysFUMMC-wS-Ww223S": {
        "camp": "monsenor",
        "group": "camping",
        "category": "CAMPING",
        "heading": "Tu carpa frente a la presa",
        "subline": "Carpas instaladas junto al paisaje natural."
    }
}

# Favor compelling destination scenes for the cover, then other distinct
# groups. A fresh unlabelled original is still eligible with generic copy
# but may not be represented as a recognized amenity.
GROUP_PRIORITY = {
    "villa-altagracia": ("cabana","camping","columpio","fogon","pabellon","panel","banos"),
    "el-valle": ("camping-playa","costa","agua"),
    "ocoa": ("cascada","sendero","terraza","banos","edificio","interior"),
    "santiago": ("piscina","jardin","mesas","terraza","alojamiento","barra"),
    "monsenor": ("camping","kayak","hamaca","bosque"),
}

def scene_for(camp, photo_id):
    scene=SCENES.get(photo_id)
    return scene if scene and scene["camp"]==canonical_camp(camp) else None

def scene_rank(camp, photo_id):
    scene=scene_for(camp,photo_id)
    if not scene:
        return 100
    priority=GROUP_PRIORITY.get(canonical_camp(camp),())
    return priority.index(scene["group"]) if scene["group"] in priority else 90
