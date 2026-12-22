# Public pack checks · 0.6.1

Windows x64, Java Edition 1.21.1, client metadata, Java 21 as an input. The scanner did not launch Minecraft, load classes or modify packs. These numbers measure declaration checks only. We have no runtime ground truth for these packs.

| Modrinth release | Loader / FML | JARs | Errors old → new | Review old → new | Simulated removal | New errors |
|---|---|---:|---:|---:|---|---:|
| [Fabulously Optimized 6.3.4](https://modrinth.com/modpack/fabulously-optimized/version/7neQaFiX) | Fabric 0.16.12 | 46 | 0 → 0 | 79 → 3 | fabric-api | 21 |
| [Fabulously Optimized 6.5.0](https://modrinth.com/modpack/fabulously-optimized/version/N276l2ON) | Fabric 0.19.3 | 48 | 0 → 0 | 103 → 13 | fabric-api | 19 |
| [Adrenaline 26.7.0+mc1.21.1.fabric](https://modrinth.com/modpack/adrenaline/version/Qh5xnWtF) | Fabric 0.20.1 | 28 | 2 → 0 | 72 → 1 | fabric-api | 5 |
| [Cobblemon Official 1.8.4](https://modrinth.com/modpack/cobblemon-neoforge/version/fF4SbfGc) | NeoForge 21.1.264 / 4.0.45 | 73 | 4 → 0 | 57 → 17 | connector | 1 |
| [Better MC BMC5 v31](https://modrinth.com/modpack/better-mc-neoforge-bmc5/version/Mo8ro6Ra) | NeoForge 21.1.176 / 4.0.39 | 268 | 15 → 0 | 192 → 52 | kotlinforforge | 2 |

Old means 0.6.0 on identical inputs. Reviews include unreadable files, ambiguous providers and unknown rules. Counts can include repeated occurrences. All six 0.6.1 Windows executable reports matched source JSON including the FO 6.3.4 → 6.5.0 comparison. It lists 88 ID/version rows and 93 dependency rule rows including nested occurrences. Neither count is the number of updated top-level files.

## Repeat locally

Use the linked versions and verify .mrpack SHA-512 against Modrinth metadata. Include required client JARs under mods/ and direct JARs under overrides/mods/ and client-overrides/mods/. Check each required file against index SHA-512 and overrides byte for byte. Ignore optional files and subdirectory caches. BMC5 includes 18 top-level overrides. Run the first CLI example in the README for FO. For each individual pack, omit target flags and set the loader and versions above. Repeat with --exclude and the named ID, leaving files untouched. The two NeoForge simulations remove whole JarJar containers.

## What changed

- Literal newlines in Fabric descriptions hid modules. JarJar carriers without their own TOML hid Connector and Kotlin for Forge. Both cases now have synthetic tests.
- Matching nested providers appear under all dependencies. Mixed results remain reviewable. Adrenaline's nested native math module requests Java 25. Its activation is unresolved at Java 21. No claim is made that it runs.
- Fabric Loader [0.16.12](https://maven.fabricmc.net/net/fabricmc/fabric-loader/0.16.12/), [0.19.3](https://maven.fabricmc.net/net/fabricmc/fabric-loader/0.19.3/) and [0.20.1](https://maven.fabricmc.net/net/fabricmc/fabric-loader/0.20.1/) contain MixinExtras 0.4.1, 0.5.4 and 0.5.5 respectively. Other modern versions require manual verification when a dependency relies on that bundle.
- For Minecraft 1.21.1, VersionSupportMatrix in FML [4.0.39](https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.39/) and [4.0.45](https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.45/) also checks Minecraft 1.21 and NeoForge 21.0.166. The fallback is restricted to those tested combinations.
- Remaining reviews include complex Maven versions, alternate language loaders, cross-loader metadata and conflicting candidates. A reduction in alerts does not measure accuracy.
