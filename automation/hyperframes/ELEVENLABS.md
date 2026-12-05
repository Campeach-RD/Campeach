# Narración informativa de Campeach con ElevenLabs

La usuaria aclaró el 10 de noviembre de 2026 que los reels enseñan campamentos del país y tienen finalidad informativa no comercial. Autorizó publicar la muestra aprobada y usar este formato diariamente. Se admite la cuenta Free para este uso declarado; no se exige cambiar a un plan de pago.

Voz: Laura (`FGY2WhTYpPnrIDTdsKH5`), estándar multilingüe. Modelo `eleven_multilingual_v2`, `language_code=es`, tono narrativo cercano. No afirmar que es una locutora nativa dominicana. La muestra aprobada tiene 28.26 s de narración en un video de 32 s.

El 14 de noviembre de 2026 la usuaria pidió retirar `Narración: elevenlabs.io` de todos los captions futuros. El generador conserva el título, la ubicación, los precios, las condiciones y el CTA del plan editorial, sin añadir una mención al proveedor de voz. Esta preferencia reemplaza la inserción automática anterior.

El audio de los clips originales está siempre silenciado. La API recibe el guion completo; su alineación se comprueba carácter por carácter. Un error de credenciales, acceso o cuota detiene la publicación, sin sustituir la voz por el audio original o por un reel antiguo.

Programación: un reel nuevo diario, todos los días a las 11:00 a. m. de Santo Domingo. Un único workflow sustituye la programación anterior. Los carruseles conservan su programación independiente. La clave está en los secretos cifrados de GitHub Actions y no se incorpora al código. La cuota mensual de la cuenta sigue siendo la que aplique ElevenLabs.

## Recuperación del 5 de diciembre de 2026

La cuenta tenía 143 créditos disponibles y una narración de prueba necesitaba 459. El rechazo HTTP 401 correspondía a `quota_exceeded`, no a una clave caducada. La API indicó renovación el 11 de diciembre de 2026.

La usuaria autorizó otra voz gratuita temporalmente. `CAMPEACH_QUOTA_FALLBACK=edge-tts` habilita `es-DO-RamonaNeural` únicamente cuando ElevenLabs rechaza por cuota. Se vuelve a intentar ElevenLabs en cada generación y se recupera automáticamente cuando haya créditos suficientes. Los errores de autenticación siguen deteniendo el proceso. El diagnóstico registra el proveedor usado realmente.

La voz temporal se probó con seis segmentos completos: 37.672 segundos, sin audio original. Se actualizó edge-tts a 7.4.2; la versión anterior devolvía HTTP 403.

Las publicaciones usan URLs de medios vinculadas al commit de GitHub, sin esperar a desplegar todo el archivo de videos de la web. La espera de carruseles identifica el turno programado original; una ejecución retrasada no espera hasta la tarde del día siguiente. Las ejecuciones manuales publican cuando los medios están listos.
