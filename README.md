# Bextoft Star Reports

Reading page and report engine for Bextoft Spiritual Guidance.

## Settings (environment variables)
- `ANTHROPIC_API_KEY`: the key from console.anthropic.com
- `WIX_SHARED_SECRET`: a long random password, the same one goes in the Wix secrets manager
- `PRICES_GBP` (optional): e.g. `{"birth": 30, "pastlife": 30, "solar": 30, "business": 50}`
- `DATA_DIR`: where orders and PDFs are kept (mount a persistent disk here, default /data)

## Licence
Copyright (C) 2026 Rebecca Tofts, Bextoft Spiritual Guidance.

This program is free software: you can redistribute it and/or modify it under the terms of the GNU Affero General Public License as published by the Free Software Foundation, version 3 or later. See LICENSE. It uses the Swiss Ephemeris (Astrodienst AG) under the AGPL. Fonts are under the SIL Open Font License (Great Vibes, Cinzel, Lora) and the DejaVu font licence.
