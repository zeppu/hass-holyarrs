# Brand icons

The integration ships its own icon in `custom_components/holyarrs/brand/`
(`icon.png` 256×256 and `icon@2x.png` 512×512). Home Assistant 2026.3 and later
read it from there, so no pull request to
[home-assistant/brands](https://github.com/home-assistant/brands) is needed for
those versions. The source is `assets/icon.svg`.

Older Home Assistant versions, and HACS's own listing, still look in the brands
repository. To cover them, open a PR there adding `custom_integrations/holyarrs/`
with:

| File            | Size                          |
| --------------- | ----------------------------- |
| `icon.png`      | 256×256 (square)              |
| `icon@2x.png`   | 512×512 (square)              |
| `logo.png`      | shortest side 128–256         |
| `logo@2x.png`   | shortest side 256–512         |

PNG, transparent background, trimmed. See the brands repo README for the
current rules. The icon uses the HolyArrs mark, which belongs to the HolyArrs
project: check you have their permission before submitting it. After it merges,
remove `ignore: brands` from `.github/workflows/validate.yml`.
