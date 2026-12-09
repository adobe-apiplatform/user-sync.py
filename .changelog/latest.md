# Fixes

- #873 Handle "unknown" identity types
- #874 Update CI config for modern runners
- #875 Fix for windows credentials in the Sign client config
- #877 Update HTTP dependencies, PyCryptodome, schema, and package builds
- #878 Add regression tests for unknown identities and Sign credentials

# Notes

- Windows archives, including the no-extension variant, are now published directly
  alongside Linux archives. Windows executables are unsigned because the previous
  signing service has been retired.
- Python 3.10 or newer is required; release builds use Python 3.12.
- PyCryptodome remains on the 3.x series to preserve encrypted-key output defaults.
- UMAPI client cryptography/PyJWT constraints remain unchanged pending an upstream
  client release. The legacy Okta SDK and connector are unchanged.
