# GO-CLOSED-CHAT-WAKEUP — roadmap de certificación

[English](CLOSED_CHAT_WAKEUP_ROADMAP_EN.md) | [Operación](OPERATIONS_ES.md)

**Fecha:** 2026-12-19 · **Distribución:** v0.0.1-beta.1

Este roadmap define cómo certificar la reactivación de una conversación de ChatGPT normal completamente cerrada. Es el único objetivo del MVP que permanece **pendiente** y depende del soporte del host, no del código ACP.

## 1. Estado actual

| Mecanismo | Estado | Evidencia |
|---|---|---|
| Active View recuperable | **GO** | D01–D07: entrega recuperable al restaurar el widget original, incluida expiración de lease de 30 min (D07-A, `LEASE_RECOVERED`) |
| MCP Events (experimental) | **No certificado** | Requiere conversación elegible para ejecución en la nube; consulta de capacidades devolvió HTTP 429 de la infraestructura de OpenAI |
| Reactivación con chat cerrado | **Pendiente** | No existe prueba válida de despertar con ChatGPT normal completamente cerrado |

**Límite conocido:** la documentación oficialconfirma que MCP Events permite entregar eventos a una conversación suscrita, pero **no** demuestra que esté disponible en todas las conversaciones convencionales de ChatGPT. No se asume disponibilidad universal.

## 2. Criterio de aceptación

GO-CLOSED-CHAT-WAKEUP se declara **solo** cuando se demuestra, en una conversación de ChatGPT normal elegible:

1. El chat se cierra completamente (pestaña cerrada, sin widget activo).
2. Un evento MCP llega a la conversación suscrita y la reactiva.
3. La continuación automática se completa con resultados completos, digest SHA-256 independiente, un claim, un retorno de host, revisión y ACK persistente.
4. No se repiten despachos ni entregas inciertas.

No se declara GO por inferencia, por pruebas simuladas ni por la disponibilidad del mecanismo en otro cliente.

## 3. Fases de certificación

### Fase 1 — Elegibilidad del host (bloqueante)

| Paso | Acción | Criterio |
|---|---|---|
| 1.1 | Verificar que la cuenta/workspace es elegible para ejecución enla nube | La conversación aparece como elegible en la documentación oficial o en la respuesta del host |
| 1.2 | Consultar el endpoint de capacidades MCP sin sobrecargar | Respuesta 200 con soporte de eventos; si persiste HTTP 429, esperar y reintentar con backoff |
| 1.3 | Confirmar suscripción de la conversación al canal de eventos | El host confirma la suscripción sin error |

**Salida:** elegibilidad confirmada o bloqueo documentado. Si no hay elegibilidad, el GO permanece pendiente y no se simula.

### Fase 2 — Suscripción y entrega de evento

| Paso | Acción | Criterio |
|---|---|---|
| 2.1 | Suscribir la conversación de prueba al canal de eventos MCP | Suscripción confirmada |
| 2.2 | Cerrar completamente la pestaña del chat | Sin widget activo, sin polling |
| 2.3 | Emitir un evento MCP de reactivación con clave de idempotencia única | El evento se registra como entregado |
| 2.4 | Reabrir el chat y verificar la reactivación | La conversación muestra el evento y la continuación |

**Salida:** reactivación observada o fallo documentado con traza.

### Fase 3 — Continuación automática completa

| Paso | Acción | Criterio |
|---|---|---|
| 3.1 | Recuperar `batch_results` hasta `next=null` | Resultados completos |
| 3.2 | Recalcular el digest SHA-256 de forma independiente | Digest MATCH |
| 3.3 | Verificar un claim exclusivo y un retorno de host | Sin duplicados |
| 3.4 | Revisar y ejecutar `batch_ack` una vez con Event ID y digest originales | ACK persistente |
| 3.5 | Confirmar `review_acknowledged=true` y `delivery_state=REVIEW_ACKNOWLEDGED` | Estado persistente |

**Salida:** GO-CLOSED-CHAT-WAKEUP si todos los criterios se cumplen; NO-GO documentado si alguno falla.

### Fase 4 — Regresión y publicación

| Paso | Acción | Criterio |
|---|---|---|
| 4.1 | Ejecutar regresión integral (gateway, bridge, research, multicli) | 44/44 PASS |
| 4.2 | Verificar que no se modificaron autorizaciones, grants ni estado de producción | Sin cambios |
| 4.3 | Publicar la versión establecon el veredicto | Versión publicada con evidencia |

## 4. Riesgos y limitaciones

| Riesgo | Mitigación |
|---|---|
| La conversación no es elegible para ejecución en la nube | Documentar el bloqueo; no simular el GO |
| HTTP 429 persistente de la infraestructura de OpenAI | Reintentar con backoff; no forzar la consulta |
| El evento no reactiva el chat cerrado | Registrar la traza; mantener Active View recuperable como mecanismo válido |
| Duplicación de despachos | Claves de idempotencia únicas; nunca reenviar entregas inciertas |

## 5. Relación con los demás GO

| GO | Estado | Dependencia |
|---|---|---|
| GO-MCP-CORE-MVP | PASS | — |
| GO-NORMAL-BATCH-RECOVERABLE | PASS | — |
| GO-ELEVATED-WINDOWS | PASS | — |
| GO-TRUSTED-PROFILE-CHECK | PASS | — |
| GO-NEGATIVE-TRUST-CHECK | PASS | — |
| GO-BETA-LAUNCHER-INSTALL | PASS | — |
| GO-GITHUB-SYNC | PASS | — |
| GO-BETA-PUBLICATION | PASS | — |
| GO-WSL-LOCAL-ROOT | PASS | — |
| GO-WINDOWS-ADMIN | PASS | — |
| GO-SCOPED-UNATTENDED | PASS| — |
| GO-TRUST-PERSISTENCE | PASS | — |
| GO-TRUST-REVOCATION | PASS | — |
| GO-WSL-ADMIN-OPS | PASS | Root Broker V1 |
| GO-ROOT-ABSOLUTE | Fuera de alcance beta | — |
| GO-UNIVERSAL-APPROVAL-FREE | Pendiente | Extender confianza a operaciones específicas |
| GO-CLOSED-CHAT-WAKEUP | **Pendiente** | **Este roadmap** |

## 6. Próximos pasos inmediatos

1. Confirmar la elegibilidad de la conversación de prueba para ejecución en la nube (Fase 1).
2. Si es elegible, ejecutar la suscripción y la entrega de evento (Fase 2).
3. Si no es elegible, documentar el bloqueo y mantener Active View recuperable como mecanismo de entrega válido.
4. No declarar GO-CLOSED-CHAT-WAKEUP sin evidencia real de reactivación con chat cerrado.