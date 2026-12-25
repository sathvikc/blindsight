# Plugin reference

## Plugins

Third-party packages can register additional extraction modules without forking Blindsight, through a standard Python entry point — install a plugin package alongside Blindsight and it becomes available under `--enable-plugins`.

A plugin package declares its modules under the `blindsight.modules` group in its own `pyproject.toml`:

```toml
[project.entry-points."blindsight.modules"]
my_module = "my_package.my_module"
```

The dotted path must resolve to an object satisfying the same module contract every built-in module follows — `NAME`, `TITLE`, `run(ctx)`, `render(data)` (see [`AGENTS.md`](../../AGENTS.md#the-module-contract) for the exact shape). Once such a package is installed in the same environment, opt into loading it — plugins are **off by default everywhere**, since loading one means running arbitrary third-party code:

```bash
python blindsight.py photo.jpg --enable-plugins
```

```python
from blindsight import extract
descriptor = extract("photo.jpg", enable_plugins=True)
```

```bash
BLINDSIGHT_ENABLE_PLUGINS=1 python -m blindsight.mcp_server   # MCP server
```

Plugins always run *after* every built-in module — the built-in output order stays exactly as deliberate as it always was (see `REGISTRY` in `blindsight/modules/__init__.py`) — and a plugin cannot claim a `NAME` already used by a built-in module or another plugin. A plugin that fails to import or doesn't match the contract is skipped with a warning: one bad plugin never breaks discovery of the others, or of the built-ins, following the same graceful-degradation contract every built-in module already honors for its own failures.

For visible pixel analysis, use `ctx.visual_pil` (full resolution), `ctx.rgb`, `ctx.gray` or `ctx.bgr`. `ctx.pil` retains the decoded source, including raw alpha and metadata, for existing plugins. In explicit display mode, `ctx.visual_pil`, `ctx.rgb`, `ctx.gray`, `ctx.bgr` and `ctx.width/height` refer to the display raster; `ctx.pil` retains native decoded pixels. Use the visual fields for measured coordinates. Plugin code can inspect that raw image; the white-composite rule is a built-in extraction contract, not a plugin sandbox.
