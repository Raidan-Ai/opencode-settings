# Raidan OpenCode Settings — v3 rebuild

Provider-neutral configuration distribution for **OpenCode 2.0.4+**. This is not a new agent runtime or a model gateway. It rebuilds the former bundle of 50 agents, hundreds of skills, commands, context, plugins, tools and dashboard into a smaller native core plus original upstream sources. Legacy files are retained in Git history, not installed by v3.

## Architecture

- Native OpenCode 2 configuration, 14 curated role definitions and 7 commands; no fixed model, endpoint, key or provider.
- Engineering skills from Farmage, Anthropic and Vercel; optional Cloudflare and NVIDIA catalogs. Each install clones original repositories, copies complete skill folders and records exact commit hashes. Duplicate IDs keep the first source and are recorded.
- Optional, mutually exclusive Superpowers or OpenCode Orchestrator workflows; Plannotator review UI may be selected separately. No legacy V1 plugin code is copied.
- Opt-in MCP: Context7, GitHub, Playwright, Chrome DevTools, Cloudflare, Notion, Hugging Face. Further integrations in sources.json are reference-only until manually provisioned.
- Read-only localhost dashboard, portable installer, static doctor, timestamped backups and offline tests.
- Existing legacy global settings, root project opencode.json(c), and compatibility skills outside the managed directory may still be discovered by OpenCode. This installer does not delete external configs or stored credentials.

## Install

Requirements: Python 3.10+, Git, OpenCode 2.0.4+. Node.js/npm required for npm-backed plugins/MCP; Orchestrator requires Node 24+. Close OpenCode before replacing a profile. Clone this repository into a dedicated directory.

Windows PowerShell:
```powershell
py -3 install.py install --project D:\MyProject --dry-run
py -3 install.py install --project D:\MyProject --profiles core cloud --plugins superpowers --mcp context7
py -3 install.py doctor --project D:\MyProject
```

Linux/macOS:
```bash
python3 install.py install --project ~/work/my-project --profiles core cloud --plugins superpowers --mcp context7
python3 install.py doctor --project ~/work/my-project
```

For a global profile, use `--global` instead of `--project`. Existing unmanaged directory: the installer refuses by default. Add `--replace` only if you accept a complete replacement after a sibling backup is created. A managed profile reinstall also replaces that directory after making a backup. Do not store your only copy of custom project data there. Other files and credentials outside it are untouched. Restore by moving the new directory aside and renaming the printed backup to its original name.

Install native-only with `--no-upstream` for testing; add `--profiles core cloud nvidia` for the full catalog. Re-run install with the same arguments to update from upstream; add `--locked` to reuse previous recorded commits. Plugins are installed by OpenCode itself on load, not by the bootstrap; verify them separately. A lock pins skill-source commits only, not remote MCP or npm runtime dependencies.

To use the old mission workflow, choose `--plugins orchestrator` instead of Superpowers. Its native Commander and /task come from upstream. For a lightweight setup omit plugins and choose raidan-commander in OpenCode. On Windows, if Superpowers git package fails, follow its upstream npm local-package workaround.

Select your own provider and model in OpenCode via its normal connect/model interface. The bundle deliberately does not configure them.

## Verify

```bash
python -m unittest discover -s tests
opencode debug config
opencode plugin list
opencode mcp list
```

Use the skill tool to discover and load a skill; test one native agent/command and each selected plugin or MCP. Static doctor does not imply live connectivity. Never put secrets into the repository. GitHub MCP requires GITHUB_TOKEN in the process environment before installation and use. Cloudflare/Notion/Hugging Face may require their own authentication.

```bash
python dashboard.py --profile /path/to/project/.opencode
# localhost:8877
python install.py uninstall --project /path/to/project --dry-run
```
Uninstall moves only a managed profile to a backup; it does not delete user directories.

## Sources and migration

See sources.json for the maintained upstream catalog; official OpenCode migration guide: https://opencode.ai/docs/migrate-v1/. Original source licenses apply. NVIDIA signatures, third-party skill instructions, plugin hooks and external services must be reviewed before use; a commit hash records provenance but is not a security attestation.

No claim of runtime compatibility is made until the Windows/Linux tests and OpenCode smoke tests pass. This rebuild does not install a model or modify existing model credentials.
