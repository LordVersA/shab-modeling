# Source record

The user supplied astra-blender-python-scripts.zip, SHA-256
9ffdfd08d545f93a7c027b326d88f3a39f678eda39e4ef5ff54a1705a92cec4e.

shab_modeling/astra.py adapts lines 1–34 and 109–261 of astra-pickup-truck.py.
The geometry builder now owns its BMesh and slots per part, exposes bevel resolution and validates inputs. The other eleven generators and truck-specific assets are excluded.

The archive had no stated license. On 2026-12-20 the project owner cleared the code and the models made with it for unrestricted use. Pass generated models through the engine intake with `--license own`.

## Optional tools

- [UniRig](https://github.com/VAST-AI-Research/UniRig/tree/6793c6640ff01c8fb389f3993434124bb43d2933) at 6793c6640ff01c8fb389f3993434124bb43d2933. Its MIT code checkout, model weights and sample assets are excluded from the archive. Check rights separately for datasets and examples.
- [BlenderProc](https://github.com/DLR-RM/BlenderProc/tree/76bd8b82ee19489843578ff045298642197bf883) at 76bd8b82ee19489843578ff045298642197bf883. Run from its GPL source checkout in a separate process. No checkout or environment is bundled.
- [xatlas-python](https://github.com/mworchel/xatlas-python) 0.0.11 supplies the compiled bindings to [xatlas](https://github.com/jpcy/xatlas). Installed separately.
