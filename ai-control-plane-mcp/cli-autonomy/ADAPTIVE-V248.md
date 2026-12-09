# ACP 2.4.8-rc1 — progress plans, shared concurrency, safe configuration reload

## MON-03 (partial)
New optional `agent_submit(..., progress_plan_enabled=true)` binds telemetry to the job and preserves its stored original prompt. The operator may set `"progress_plan_workspaces": ["test"]` for automatic opt-in on NEW submissions to named workspaces. An explicit false overrides that default. The default is off; a compatible verified worker must be alive. Existing jobs and same-idempotency submissions are unchanged. The appended advisory instructs the CLI to report a fixed meaningful total and completed deliverables through the existing job-local reporter, only when task constraints permit. No tool permission is granted, no watchdog reset, no final answer change requested. The actual CLI can decline or fail to report; its declared progress is not independently verified, not a guaranteed ETA, and a changed denominator is rejected. Real Forge/Pax qualification remains pending.

## CFG-01/02
Only enumerated scheduler fields can reload; all other configuration requires coordinated restart. Reject malformed JSON, non-object roots, and immutable-field drift, deny new claims until the config is valid again; active jobs retain old config. Rebuild effective admission from the complete new scheduler config, including root-level fallback settings, before replacing the snapshot. No privilege, workspace, adapter, pending-limit, grant or recovery policy hot change. Worker-local configuration only; full coordinated proxy reload not implemented.

## QUO-01/02
Optional locally declared `"provider_groups": {"shared":{"limit":2,"adapters":["forge","pax"]}}` constrains concurrent jobs across registered adapters, including pre-launch fallback. The queue transaction is authoritative, and unresolved interrupted jobs retain their group capacity until existing recovery reconciliation. No new quota values are installed by default. Ungrouped adapters are explicitly unclassified. This is a declared concurrency budget, not a measured upstream account/model quota or a GPU affinity policy. Model and device qualification remain separate.

## Español
Progreso automático opt-in por trabajo o workspace para nuevos envíos. El denominador procede de un plan declarado por la carga y no equivale a verificación semántica. Presupuestos de concurrencia compartidos opcionales entre adaptadores y recarga de política del scheduler con rechazo de cambios incompatibles. Mantener configuración existente, no ampliar permisos ni habilitar recuperación de agentes arbitrarios.
