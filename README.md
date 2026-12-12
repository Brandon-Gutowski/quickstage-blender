# Studio Softbox & Gobo Quick-Stage

A procedural Cycles studio lighting rig for Blender 4.2+. Select a hero product, click **Auto-Fit Studio Rig**, and get a calibrated 3-point softbox setup, cyclorama sweep, and optional gobo card with zero external image textures.

Everything the add-on creates lives inside the `QuickStage_Rig` collection and uses a `QS_` prefix, so it stays out of your scene hierarchy. Light power scales automatically with your hero's bounding box, which means a 12 cm bottle and a 1.5 m appliance land at the same exposure.

## Install (Blender 4.2+)

1. Open **Edit > Preferences > Get Extensions**.
2. Click the top-right dropdown menu and choose **Install from Disk...**.
3. Select the `quickstage` `.zip` file and enable the extension.

## Quick Start

1. **Select your hero mesh object(s).** The rig aligns to world axes with the camera side at `-Y` looking toward `+Y`, so frame from `-Y` or rotate your hero to face `-Y`.
2. **Open `View3D > N-Panel > QuickStage` and click `Auto-Fit Studio Rig`.** This builds the softboxes (`Key`, `Fill`, `Rim`), target empty, gobo card, and cyc sweep sized to your selection. Running Auto-Fit again updates the rig in place without duplicating objects.
3. **Pick a preset and tweak.** Use **Rig Exposure** for overall brightness, switch between **Key / Fill / Rim** (with per-light Mute and Solo) to adjust individual softboxes, or open **Procedural Gobo** and **Cyclorama Sweep**. Edited presets show an `*` next to their name; click **Reset Preset** to restore the defaults.

## Presets

| Preset | Look & Setup | Best For |
|---|---|---|
| **Clean Commercial** *(default)* | Balanced neutral lighting (6500 K), large square key, broad fill, subtle rim, mid-grey cyc (`#9E9E9E`). | Everyday packshots, lookdev, quick client WIPs. |
| **Dramatic Rim** | Tight key, almost no fill, hot strip rim, dark charcoal cyc (`#1E1F22`) with linear softbox rolloff. | Hero reveals, dark-mode renders, sleek metal and glass highlights. |
| **Warm Lifestyle** | Large 4000 K radial key, cool sky fill, warm cream-sand cyc (`#D9C7A8`). | Editorial shots, food and bev, CPG packaging. |
| **High-Key Packshot** | Overhead-leaning key, near-equal fill, near-white cyc (`#F9F9F9`) with **Shadow Catcher** turned on. | E-commerce cutouts and alpha-composited packshots. |
| **Moody Tech** | Cool-neutral tight key with heavy linear gradient, 8000 K strip rim from the opposite side, dark slate cyc (`#2B3340`). | Electronics, industrial design, hardware renders. |
| **Sunlit Window** | Small distant 5000 K key (35° spread), **Window Mullions** gobo turned on, cool bounce fill, warm plaster cyc (`#E8DFD0`). | Natural directional sunlight and architectural shadow patterns. |

## Quick Tips

- **Cycles only.** The softbox shaders, beam spread, and shadow catcher require Cycles. If your scene is set to EEVEE, the top of the panel shows a warning with a **Switch to Cycles** button. It will never change your render engine silently.
- **Procedural Gobo & the 60° spread cap.** Gobos (`Venetian Blinds`, `Window Mullions`, `Dappled Foliage`) work via a shadow-only blocker card (`QS_Gobo_Card`) placed along the Key axis, just like a real flag. While Gobo is enabled, Key **Beam Spread** caps at 60° so light does not spill around the card and wash out the pattern. Drop spread to 25° to 40° for a tighter sunbeam pool, and adjust Key **Size** or **Edge Softness** to control shadow crispness.
- **High-Key Shadow Catcher + Film Transparent.** `High-Key Packshot` enables Shadow Catcher on the cyc automatically. If your render still has a solid background, click **Enable Film Transparent** inside the **Cyclorama Sweep** panel to output clean shadows in alpha.
- **Safe `Clear Rig`.** Clicking **Clear Rig** asks for confirmation, deletes everything inside `QuickStage_Rig`, removes the collection, and purges only orphaned `QS_` data-blocks. It never runs a global orphan purge, so your own unused materials, meshes, and lights stay untouched.
