# Brand icons — TODO

HACS and Home Assistant show the integration's icon from the
[home-assistant/brands](https://github.com/home-assistant/brands) repository.
Nothing is here yet, on purpose: the HolyArrs logo belongs to the HolyArrs
project, so only add it once you have their permission to use it.

When you have it, open a PR to `home-assistant/brands` adding
`custom_integrations/holyarrs/` with:

| File            | Size                          |
| --------------- | ----------------------------- |
| `icon.png`      | 256×256 (square)              |
| `icon@2x.png`   | 512×512 (square)              |
| `logo.png`      | shortest side 128–256         |
| `logo@2x.png`   | shortest side 256–512         |

PNG, transparent background, trimmed. See the brands repo README for the
current rules. After it merges, remove `ignore: brands` from
`.github/workflows/validate.yml`.
