# Progreso — Revisar la entrega con evidencias, comparación y métricas

## 2026-12-16 — Feature specified

Sin preguntas abiertas. Siguiente paso: confirmar la propuesta y su prototipo antes de implementar.

- Contract confirmed automatically [automatic] (2026-12-16): `afe1bebd41e6f006c82858734fb08f9591e17a5d8806b76689785b5385ed1d1d`

## 2026-12-16 — Revisión de la entrega en Workflow Board 1.1.0

- Hecho, fase 1. EJE-011 usa coverage e informes. EJE-012 cruza marcos y galería o PNG con JSON. EJE-013 usa intervalos o sesiones, separa cero de ausencia y excluye reenvíos. 1080/420 s, 12400/3800 tokens y 1 ronda en test_EJE_013_medidas. README, plugins 1.1.0, catálogo OpenCode y contratos 9/10 comprobados.
- verify-handoff --actor implementer, 7/7 escenarios. Con VISUAL_PYTHON, scripts/test_artifact_browser.py 8/8 y test_review_browser.py 1/1 Chromium, test_board_mobile.py 9/9 Chromium/WebKit. Corregí caché, selección por teclado y desplazamiento del iframe.
- scripts/dump_portal_screens.py revision-entrega, 12 volcados a 960/1440×900, 320×1800 y 960×3400 al 200 %. Precheck limpio 77665de4bd9287ada4a00ce2263a5161b37ef03a3b628ffc45beed3ab9c60bfb. Añadí alturas para medir títulos bajo el pliegue. E2E pareja desplaza títulos, selectores y acciones a 390/639/641/1440×900 y 960×900 al 200 %.
- Referencia local con .open en el marco, tarjeta example de screens.json, Resumen y Comparar. Se conservan jerarquía, pestañas, píldoras y colores del kit. Reloj de prueba y pie real del tablero. Sin bloqueos.
- Siguiente paso. Validación funcional independiente y luego visual.

## 2026-12-16 — Distinguir consumo ausente, parcial y cero

- Hecho. EJE-013-consumo. stream_tokens conserva los contadores observados y marca turnos incompletos. Board.spent transmite la cobertura al resumen. Catálogo OpenCode actualizado.
- Verificación. BoardTest.test_EJE_013_parcial usa stream_tokens y el registro de sesiones. Sin eventos da ausencia, dos ceros dan 0 completo, solo entrada da 10 parcial y la mezcla da 3 parcial. check-tests y verify-handoff correctos, siete casos y ambas comprobaciones generales. Precheck de los 12 volcados existentes sin hallazgos, bdc01df51ef58f5d5495d80b6a5ca646d49bca42af39156dc1adfd7b427afc7a.
- Decisiones. Sin cambios de presentación ni desviaciones. Se respetan los totales históricos explícitos, que no siempre permiten reconstruir la cobertura.
- Bloqueos. Ninguno.
- Siguiente paso. Validar de forma independiente EJE-013-parcial y continuar con la revisión visual.
