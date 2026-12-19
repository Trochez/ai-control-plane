# Current release / Versión actual — 2026-12-19

[English](OPERATIONS_EN.md) | [Español](OPERATIONS_ES.md)

**2.4.8-rc1 / 65-tool qualified local configuration.** Older examples below are historical; use current operations guide and root README for daily startup and update. / Los ejemplos antiguos de abajo son históricos; usa la guía actual de operación y README principal.

# Validation / Validación

## Source provenance / Procedencia

Original available distribution: `ai-control-plane-mcp-v1.0.1.zip` (2026-11-17), SHA-256 `7eb2015bd5dd867c7031b071addcb91c29097dac3f2034debc56a19c4c7268b8`. Earlier package 1.0.0: `6702a599b47c53772fb4148d10890e02034e7a84b927c680920210abbad7743e`. Both matched their accompanying checksum files. Version 1.0.1 fixes creation of new files when DrvFs rejects redundant chmod; existing-file mode preservation remains required. The source archive is preserved unchanged. The original source files retain their release contents; the guides and validation notes are additions.

The package metadata is 1.0.1 but the server's handshake and `server_info` report the hard-coded string 1.0.0. Consequently, the user's runtime log alone cannot distinguish an installed 1.0.0 from 1.0.1. No unverified claim of a byte-identical installed server is made. / Los metadatos del paquete indican 1.0.1, pero el servidor anuncia 1.0.0; por ello el log no demuestra cuál de las dos versiones está instalada. No se afirma identidad binaria con el host.

## Reproduced tests / Pruebas reproducidas

The original 1.0.1 ZIP was extracted and tested using `python -m unittest discover -s tests -v`: **16 tests passed** in a Linux build environment. Covered: initialization/discovery, real STDIO subprocess, read/search, traversal and symlink denial, output redaction, exact one-use approval, non-interactive CLI approval rejection, grant and SHA lock, new-file DrvFs chmod regression (mocked), mode preservation/fail closed for replacements, deletion approval, optional Workspace Agent mock, HTTP auth/protocol and public binding rejection. This is not a complete security audit or a live DrvFs write qualification.

## Reported live acceptance / Aceptación real reportada

The operator supplied transcripts of successful Windows PowerShell → WSL2 → ACP STDIO integrations with Codex CLI and Pax CLI in November 2026. The following results are based on those transcripts, not a new live run from the publishing environment:

| Gate / Prueba | Codex | Pax |
|---|---|---|
| Discover 24 tools / Descubrir herramientas | PASS | PASS |
| server_info, list_roots | PASS | PASS |
| read_file and small-file SHA-256 | PASS | PASS |
| git_status on configured trusted root | PASS | PASS |
| request_action + human local approve + execute_action whoami | PASS | PASS |
| Reject reused approval ID / Rechazo de ID reutilizado | PASS | PASS |

Both clients ran the harmless command as the dedicated user; `exit_code=0`. The Git ownership guard was resolved with a repository-specific safe.directory. A large-file metadata request correctly returned `File exceeds read limit`. Reuse was rejected with the generic exact/unused approval error; the live error alone does not distinguish consumption from expiration. Unit tests cover exact use-once behavior. No tokens, real request IDs, local state database, actual root paths or user logs are included in this publication.

`LOCAL_GO` and `PAX_MCP_LOCAL_GO` refer to these local acceptance gates, not 100% coverage of the 24 tools. Not qualified: public/remote ChatGPT connector, all SSH/Docker and write cases on the operator's host, macOS/Windows-native server, combined Graph Execution/Temporal/Pax orchestration, or AI Loop web delivery. The source gateway's plan action passes only one plan argument; newer AI Loop launchers may need an operator-reviewed adapter.
