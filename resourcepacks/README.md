# Equinox Armory (Java 1.21.5 – 1.21.11+)

Three **32× (HD)** armor sets plus weapons. Armor textures are 128×64 and icons are 32×32. They're built on vanilla items, so **no mods are needed**.

| Set | Helmet | Body | Weapon | Dyeable parts |
|---|---|---|---|---|
| **Voidreaper** | Hood with a half-skull mask (2D) | Ribcage tunic, shoulder drape, bone bracers | **Void Glaive** (3D double-bladed, +1 reach) | hood, drape, sleeves, trousers |
| **Gravewarden** | Skull cowl with glowing eyes (**3D**) | Robe, bone pauldrons, vertebra bandolier, bone boots | **Grave Sickle** ×2 (2D, dual-wield) | cowl, robe, sleeves |
| **Corsair** | Tricorn hat + bandit bandana (**3D**) | Light: open vest, bandolier, armbands, sash, cuffed boots | **Corsair's Cutlass** (2D) | bandana, feather, armbands, waist sash |

Previews: `previews/` (front · side · back · re-dyed).

## Install
1. **Resource pack**: put `equinox-armory-resourcepack.zip` in `.minecraft/resourcepacks` (or set it as the server resource pack).
2. **Data pack**: put `equinox-armory-datapack.zip` in `<world>/datapacks`, then run `/reload`.
3. Get the items:
   - `/function equinox:give/voidreaper`
   - `/function equinox:give/gravewarden`
   - `/function equinox:give/corsair`
   - `/function equinox:give/all`

## Dyeing
Every piece is based on leather armor. You dye it the vanilla way (armor + dyes in a crafting grid) and wash it in a cauldron.
Only the cloth (the sash/robe layer) takes the dye. Bone, metal and leather stay their own color.
Undyed pieces fall back to the set's default color (purple, purple, red).

## Editing in Blockbench
- 3D models (`assets/equinox/models/item/*_3d.json`) open directly with **File → Open Model**.
  Use the *Display* tab → *Head* slot to preview the hats on a player.
- Armor textures live in `assets/equinox/textures/entity/equipment/`. `<set>.png` is the fixed layer and `<set>_cloth.png` is the grayscale dyeable layer.
- To regenerate everything from the pixel-art source: `python3 resourcepacks/tools/build.py`.
  The texture painting code is the top half of that file, with one function per set.
