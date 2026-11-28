# Bextoft Star Reports

Reading page and report engine for Bextoft Spiritual Guidance.

## Settings (environment variables)
- `ANTHROPIC_API_KEY`: the key from console.anthropic.com
- `WIX_SHARED_SECRET`: a long random password, the same one goes in the Wix secrets manager
- `PRICES_GBP` (optional): e.g. `{"birth": 30, "pastlife": 30, "solar": 30, "business": 50}`
- `DATA_DIR`: where orders and PDFs are kept (mount a persistent disk here, default /data)
