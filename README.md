<img src="docs/icon.svg" width="84" alt="World Inspector">

# World Inspector

**What could disappear if I change my modpack?** Inspect a stopped Minecraft Java Edition world, preview a mod removal, then compare the saved result with your backup. Local HTML and JSON reports. No server plugin, uploads or mod execution.

[中文使用手册](README.zh-CN.md) · [Pack benchmarks](docs/benchmarks.md) · [Contributing](CONTRIBUTING.md) · [MIT](LICENSE)

![Two synthetic upgrade problems, one missing prerequisite and one downgrade](docs/preview.png)

## Try it without a world

[**Try the interactive Grove warehouse demo**](https://smalljerrymouse.github.io/world-inspector/?lang=en) · [Download v0.6.2](https://github.com/Smalljerrymouse/world-inspector/releases/tag/v0.6.2)

Leave 64 items in a vault or move them first. Switch between two fictional outcomes, search inventory and inspect the actual report layouts. The demo uses precomputed examples only. It cannot access your save.

From a source checkout with Python 3.13, run `python docs/demo.py` and open the printed HTML path. The fictional market depends on an orchard whose library disappeared. The kitchen also needs a newer utensil library. Look for **2** direct errors and **3** affected modules. Expand the paths to see why the market matters.

## Check your own pack

1. Exit the game or stop the server. Keep a full, untouched backup. Work on a separate copy.
2. Windows x64 users can extract the release ZIP and open **WorldInspector.exe**. From source, run `python start.py` with Tk available. Select **English** and open Quick start, or launch with `python start.py --lang en`. Switch report language from its header. Switching reloads the report and resets filters.
3. Start with **Mod dependencies**. Select the installed mods directory, loader and side. Players should choose Client instead of the default Server. The two .mrpack buttons read current and target game and loader versions only. Enter Java and, for NeoForge, FML separately.
4. Use **Upgrade checkup** with the old mods, new mods and original save copy. Review affected inventories before upgrading. Test the upgrade on another copy, save and quit. Run again with that post-upgrade save to check changes. Keep each report directory together under `~/WorldInspector-Reports`.

**Feedback** opens a local preview in each report. Copy a category, mode and version, then add redacted steps on GitHub. The desktop Feedback button opens the issue chooser after confirmation. No automatic submissions.

### Command line

Add `--lang en` or `--lang zh` to select the initial report language. Raw JSON retains the existing diagnostic strings and original IDs.

```sh
python start.py old/mods --mods fabric --side client --mc 1.21.1 --java 21 --platform 0.16.12 --target new/mods --next-platform 0.19.3 --no-open
python start.py old/mods --mods neoforge --mc 1.21.1 --platform 21.1.264 --fml 4.0.45 --java 21 --exclude examplemod --checkup --world old/save --no-open
python start.py old/save --after new/save --out reports --no-open
```

Use the same loader family and side on both sides. Default side is server. Exit codes are 0 for no flagged checks, 3 for review, 4 for declaration errors, 1 for runtime failure and 2 for invalid arguments. Always inspect the report even on exit 0.

## Coverage and limits

- Java Edition, focused on 1.21.1. Fabric v1 and NeoForge manifests. Forge-only, Quilt-only and Bedrock packs are outside the supported scope.
- Inventory, blocks and entities are separate. Selected modded storage formats are supported. Namespace matches are clues. A possible move is an upper bound, not proof of item identity.
- The tool cannot simulate runtime loader selection, scripts, mixins, arbitrary storage codecs or world migrations. Never use a clean report as permission to discard your backup.
- Use trusted local inputs only. Reports can contain coordinates, inventory contents, player aliases and filenames. [Sharing guidance](SECURITY.md).

Unofficial community project. Not approved by or associated with Mojang or Microsoft. No game files or modpacks are included.
