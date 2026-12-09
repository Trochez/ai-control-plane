# ROOT-01 — local elevated Linux profile audit

Review of Start-ACP-RootWorker.sh (SHA256 b8a3e8bbff738f527d4c391701a772f4225c081a3f8ccfb86e1d6eb20db75605). This is an audit, not authorization to run an elevated worker remotely.

## Existing protections
The script rejects nonroot/noninteractive calls and arguments, uses fixed installation/config locations, checks ownership and group/other write bits, checks private config/state, checks adapter executable and workspace roots, validates an adaptive policy, requires typed local confirmation and does not launch a tunnel. It warns that an elevated CLI is not a sandbox.

## Blocking findings
1. The venv Python runs before its executable/parent trust check. That check must precede execution; the venv and its import/startup chain require independently verified ownership and trusted provenance.
2. Checking only the adapter executable and workspace root does not validate interpreter arguments, script/config dependencies, recursive project files, symlink targets, or plugin/runtime code. A root-owned directory may contain user-controlled executable content. CLI tasks could also intentionally access host paths as root.
3. The root script explicitly discourages a remote tunnel but does not establish a technical exclusion of other root-state access paths. Private state, local-only admission, and the absence of a remotely reachable API must be independently verified.
4. Inherited environment and process privileges need a reviewed minimal environment and explicit threat model. A local confirmation is not a containment boundary, and root-owned configuration is not proof of arbitrary task safety.

ROOT-01 audit complete, ROOT-02 NO_GO until a separately reviewed local-only implementation and actual authorized qualification. Do not install or elevate through the remote connector. Use the existing nonroot Linux path for normal work.

## Actual observation
WSL UID 1001, cgroup v2 root not writable, unshare present, bwrap and podman absent, Docker CLI and systemd-run present. Shell syntax PASS; no privileged worker started. No assertion of online isolation or root qualification. The existing Windows worker is independent and unchanged by this audit.

## Español
El launcher actual exige confirmación local, pero todavía no es un límite de seguridad. Se identificó ejecución de Python antes de validar su confianza, comprobación incompleta de dependencias y falta de prueba de exclusión de acceso remoto. No se autoriza ejecutar agentes root ni ampliar permisos. ROOT-02 permanece bloqueado hasta revisión local explícita y pruebas reales.
