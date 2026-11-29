# Validación — Spec 007

> Fecha: 2026-11-29 · Resultado de `pytest` (completo, incluidos los tests del corpus): **801 passed / 0 failed**
> Alcance implementado: núcleo (38 RF) y cinco extras (RF-28, 29, 30, 33 y 38). Sin implementar: RF-8, 31 y 32.

La rama incluye el arreglo de la API (`origin/develop` fusionado), así que el test de contrato con plan pendiente pasa como test normal.

**Demo local** (no es el servicio desplegado ni un navegador): API del commit `0b9ecf6` en `127.0.0.1` con SQLite y un agente falso, y el front real de esta rama sin dobles, manejado con `AppTest`. Los 15 puntos pasaron. Aparte, con un agente lento, se comprobaron el 504 del servicio y el tiempo agotado del front (2 de 2).

Archivos de test: `app` = `tests/test_front_app.py`, `cli` = `tests/test_front_client.py`, `cfg` = `tests/test_front_config.py`, `est` = `tests/test_front_state.py`, `ais` = `tests/test_front_isolation.py`.

| RF | Cómo se comprueba | Test o comprobación manual | Resultado |
|---|---|---|---|
| RF-1 | Automático | `ais::test_front_solo_importa_lo_permitido` | ✅ |
| RF-2 | Automático | `cfg::test_lee_el_entorno` | ✅ |
| RF-3 | Automático | `app::test_sin_configuracion_no_llama`, `est::test_mensaje_de_configuracion_incompleta` | ✅ |
| RF-4 | Automático + demo local | `app::test_la_clave_no_aparece_en_pantalla`, `cli::test_mensajes_no_contienen_la_clave` | ✅ |
| RF-5 | Automático + navegador | `app::test_textos_en_espanol`. Falta revisar los textos que pone Streamlit | ⏳ navegador |
| RF-6 | Automático + demo local | `app::test_health_al_abrir_sin_api_key` | ✅ |
| RF-7 | Automático + demo local | `app::test_muestra_estado_de_la_bd` | ✅ |
| RF-9 | Automático + navegador | `app::test_chat_activo_con_health_pendiente`, `app::test_mensaje_arrancando_y_chat_utilizable`. Falta probar con un servicio dormido | ⏳ navegador |
| RF-10 | Automático | `cli::test_ask_envia_pregunta_thread_y_clave`, `app::test_muestra_thread_id_y_lo_envia` | ✅ |
| RF-11 | Automático | `cli::test_ask_envia_auto_aprobar_false` | ✅ |
| RF-12 | Automático | `est::test_sesion_nueva_crea_thread_id` | ✅ |
| RF-13 | Automático | `app::test_muestra_thread_id_y_lo_envia` | ✅ |
| RF-14 | Automático + demo local | `app::test_muestra_la_respuesta` | ✅ |
| RF-15 | Automático + navegador | `app::test_entradas_desactivadas_en_espera`, `est::test_con_una_peticion_en_curso_no_se_admite_otra`. Falta ver el indicador de espera | ⏳ navegador |
| RF-16 | Automático + demo local | `app::test_panel_con_plan_pendiente` | ✅ |
| RF-17 | Automático + demo local | `est::test_no_admite_pregunta_con_plan_pendiente` | ✅ |
| RF-18 | Automático | `cli::test_aprobar_y_rechazar` | ✅ |
| RF-19 | Automático | `cli::test_aprobar_y_rechazar` | ✅ |
| RF-20 | Automático + demo local | `cli::test_envia_comentario_si_lo_hay`, `app::test_plan_aprobado_sin_repetir_respuesta` | ✅ |
| RF-21 | Automático + demo local | `app::test_plan_aprobado_sin_repetir_respuesta` | ✅ |
| RF-22 | Automático + demo local | `app::test_plan_rechazado_permite_preguntar` | ✅ |
| RF-23 | Automático + demo local | `est::test_recarga_historial_al_cerrar_turno`, `est::test_recarga_historial_tras_decidir` | ✅ |
| RF-24 | Automático + demo local | `app::test_historial_muestra_role_content_fecha` | ✅ |
| RF-25 | Automático + demo local | `app::test_etiquetas_y_comentario` | ✅ |
| RF-26 | Automático | `cli::test_historial_404_es_vacio`, `app::test_historial_vacio_sin_error` | ✅ |
| RF-27 | Automático + demo local | `app::test_conversacion_nueva`, `est::test_conversacion_nueva` | ✅ |
| RF-34 | Automático + demo local (401) | `cli::test_error_muestra_detail`, `app::test_error_del_servicio_muestra_detail_y_sigue` | ✅ |
| RF-35 | Automático | `est::test_error_mantiene_conversacion`, `app::test_error_al_decidir_mantiene_botones_y_comentario` | ✅ |
| RF-36 | Automático | `cli::test_error_sin_detail_muestra_codigo` | ✅ |
| RF-37 | Automático | `cli::test_sin_respuesta_o_sin_conexion` | ✅ |
| RF-39 | Automático | `cli::test_health_sin_clave_y_con_30_segundos`, `cli::test_health_fallido_muestra_arrancando` | ✅ |
| RF-40 | Automático | `app::test_mensaje_arrancando_y_chat_utilizable` | ✅ |
| RF-41 | Automático | `app::test_reintentar_consulta_de_nuevo` | ✅ |
| RF-42 | Automático | `cfg::test_timeout_no_valido_usa_330`, `cfg::test_timeout_por_defecto_330` | ✅ |
| RF-43 | Automático + demo local | `cli::test_ningun_log_contiene_la_clave`; la clave no aparece en los logs del front (nivel DEBUG) ni en la salida del servidor | ✅ |
| RF-44 | Automático | `app::test_error_inesperado_sin_traza`, `cli::test_respuesta_o_fallo_inesperado` | ✅ |
| RF-45 | Automático + demo local | `app::test_etiquetas_y_comentario` | ✅ |
| RF-46 | Automático | `cli::test_mensajes_no_contienen_la_clave`, `cli::test_error_muestra_detail`, `app::test_error_inesperado_sin_traza` | ✅ |
| RF-8 (extra) | — | No implementado (con la base de datos caída solo se ve "Base de datos: error") | ❌ |
| RF-28 (extra) | Automático + demo local | `est::test_retomar_thread_carga_historial`, `app::test_retomar_tras_recargar_carga_el_historial`, `app::test_retomar_thread_sin_turnos_muestra_historial_vacio` | ✅ |
| RF-29 (extra) | Automático + demo local | `est::test_pide_confirmacion_con_plan_pendiente`, `app::test_confirmacion_al_cambiar_con_plan_pendiente` | ✅ |
| RF-30 (extra) | Automático + demo local | `est::test_cancelar_mantiene_conversacion`, `app::test_confirmacion_al_cambiar_con_plan_pendiente` | ✅ |
| RF-31 (extra) | — | No implementado: una pregunta de solo espacios o demasiado larga se envía y se muestra el 422 | ❌ |
| RF-32 (extra) | — | No implementado | ❌ |
| RF-33 (extra) | Automático | `est::test_thread_id_no_valido_no_llama`, `app::test_thread_id_no_valido_avisa_y_no_llama` | ✅ |
| RF-38 (extra) | Automático + demo local | `cli::test_504_y_tiempo_agotado_dejan_el_estado_incierto`, `cli::test_otros_fallos_no_dejan_el_estado_incierto`, `est::test_504_y_timeout_proponen_conversacion_nueva`, `app::test_aviso_claro_ante_504_y_tiempo_agotado`, `app::test_504_al_decidir_avisa_y_pide_confirmacion_para_cambiar` | ✅ |

## Criterios de finalización
- [ ] Todos los RF con test en verde, incluido el de `auto_aprobar=false`. **Parcial**: el núcleo sí, incluido `auto_aprobar=false`; faltan los extras RF-8, 31 y 32.
- [x] El README del front indica que el tiempo de espera debe superar el del servicio.
- [ ] Demo manual contra el servicio desplegado. **Pendiente**: solo se ha hecho la demo local descrita arriba, sin navegador, que incluye retomar un `thread_id`.

## Fuera de spec
- El historial muestra "Usuario" y "Asistente" en lugar de `user` y `assistant`.
- Un comentario vacío (`""`) no se muestra, aunque no sea `null`.
- El comentario escrito se conserva si la decisión falla.
- El botón Reintentar aparece ante cualquier fallo de `/health`, también ante una respuesta ilegible.
- Textos añadidos: "Servicio activo", "Comprobando el servicio…", "Esta conversación aún no tiene turnos cerrados." y "Decide sobre la propuesta".
- El aviso de estado no garantizado se mantiene hasta cambiar de conversación, aunque una petición posterior funcione.
- Tests de contrato del cliente contra la API de la spec 006, en proceso.
- Retomar el `thread_id` ya activo solo recarga el historial: conserva el chat y el plan pendiente.
- Aprobar o rechazar mientras se pide confirmación la anula.

## Veredicto
**Parcial.** El núcleo (38 RF) y RF-28, 29, 30, 33 y 38 están implementados y en verde; tres RF (5, 9 y 15) tienen además una comprobación en navegador pendiente. Faltan los extras RF-8, 31 y 32, y la demo manual contra el servicio desplegado.
