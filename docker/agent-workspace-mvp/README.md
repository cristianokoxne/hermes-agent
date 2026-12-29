# Agent Workspace MVP

This is the first runtime-only milestone for an isolated Hermes agent workspace.
It starts one persistent Camofox browser container with a visible VNC/noVNC
session. It intentionally does **not** register an MCP server or change Hermes
core code yet.

## Boundary

- The workspace runs in Docker, not on the user's Windows desktop.
- Browser profile and workspace data are persistent Docker volumes dedicated to
  the workspace ID.
- The Camofox API, VNC, and noVNC ports bind only to `127.0.0.1`.
- The container has no host-directory mount, Docker socket, or elevated
  privileges.
- This MVP is for a single workspace. Multi-workspace lifecycle, MCP tools,
  `computer_use`, and cron routing are later milestones.

## Requirements

- Docker Desktop with the Linux container engine running.
- Git and PowerShell.

## Start

From this directory, run:

```powershell
.\workspace-mvp.ps1 setup
.\workspace-mvp.ps1 start
.\workspace-mvp.ps1 status
```

`setup` clones the pinned Camofox source revision into `.runtime/` and builds
its upstream Dockerfile directly. The clone and the generated API key are
deliberately ignored by Git.

Open the visual browser at:

```text
http://127.0.0.1:16080/vnc.html?autoconnect=true&resize=scale
```

The local Camofox API is available at:

```text
http://127.0.0.1:19377
```

## Commands

```powershell
.\workspace-mvp.ps1 start
.\workspace-mvp.ps1 status
.\workspace-mvp.ps1 logs
.\workspace-mvp.ps1 open
.\workspace-mvp.ps1 stop
.\workspace-mvp.ps1 remove
```

`remove` deletes the container only. It preserves the browser and workspace
volumes. Remove those volumes manually only when you intend to erase the
workspace identity.

## Integração com Hermes

Run the installer after `setup` and `start`:

```powershell
& C:\Users\crist\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe .\configure-hermes.py
```

It makes one backup of the Hermes `config.yaml` and `.env`, then configures:

- Hermes' native Camofox backend at `http://127.0.0.1:19377`;
- `browser.camofox.managed_persistence: true`, so each Hermes profile receives
  a stable, independent browser identity;
- the `agent-workspace` stdio MCP server with only `workspace_status`,
  `workspace_start`, `workspace_stop`, and `workspace_open_viewer`.

The API key stays in Hermes' `.env`; it is never written to this repository or
to `config.yaml`. Restart Hermes after the installer finishes. Browser actions
remain Hermes' native browser tools; the MCP only controls the workspace and
returns the noVNC link for human takeover.

Depois do reinício, valide a conexão:

```powershell
hermes mcp test agent-workspace
```

Em uma conversa Hermes, peça para navegar normalmente. O backend Camofox será
usado automaticamente. Quando quiser assistir ou assumir, peça ao agente para
usar `workspace_open_viewer` e abra a URL retornada. O MCP não abre páginas nem
executa comandos arbitrários: ele só mostra status, inicia, para e fornece o
link noVNC.

### Identidade por agente

`managed_persistence` faz Hermes derivar a identidade do navegador a partir do
perfil Hermes ativo. Portanto, agentes em **perfis Hermes diferentes** recebem
cookies e estado de navegador independentes, mesmo usando este mesmo container
Camofox. Agentes dentro do mesmo perfil compartilham a mesma identidade — a
separação em múltiplos containers/workspaces é a próxima etapa do projeto.

## Verification

Run:

```powershell
.\test-workspace-mvp.ps1
```

It checks that the API and noVNC are reachable locally, that Docker has not
published the ports to non-loopback interfaces, and that Camofox can load a
harmless `example.com` tab in the visible browser.
