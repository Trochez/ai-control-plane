# AI Control Plane

## AI Control Plane MCP — local infrastructure gateway

**English · Español**

The standalone MCP server source and release are in [`ai-control-plane-mcp/`](ai-control-plane-mcp/). It is client- and model-agnostic, provides 24 tools, and supports local STDIO with explicit root policies and locally approved sensitive actions. Linux/WSL2 is the qualified architecture; Windows clients can use WSL STDIO. No browser automation, public port or paid API is necessary for local MCP operations.

| Documentation | Documentación |
|---|---|
| [Installation and operations (English)](ai-control-plane-mcp/docs/INSTALL_EN.md) | [Instalación y operación (español)](ai-control-plane-mcp/docs/INSTALL_ES.md) |
| [Validation / limitations](ai-control-plane-mcp/docs/VALIDATION.md) | [Validación / limitaciones](ai-control-plane-mcp/docs/VALIDATION.md) |
| [Security model](ai-control-plane-mcp/SECURITY.md) | [README original](ai-control-plane-mcp/README.md) |
| [Original 1.0.1 ZIP](ai-control-plane-mcp/releases/ai-control-plane-mcp-v1.0.1.zip) | [SHA-256](ai-control-plane-mcp/releases/ai-control-plane-mcp-v1.0.1.sha256) |

The original 1.0.1 package passed 16 local tests. The operator reported successful live Codex and Pax MCP integration, including local approval and reuse rejection. The source has a known runtime version-label discrepancy (reports 1.0.0 despite package version 1.0.1); see validation notes. No claim is made that all integrations are tested.

El servidor es independiente del cliente y del modelo. Usa las guías bilingües para instalar, configurar raíces, conectar cualquier cliente STDIO, probar lectura y autorización, y diagnosticar problemas. No ejecutes el servidor como root ni publiques su puerto HTTP. No incluyas configuraciones privadas, credenciales, autorizaciones o bases de estado en Git.

Historical AI Loop/control-plane files remain in the repository. The MCP is a standalone component; its local acceptance does not qualify the historical browser automation pipeline.
