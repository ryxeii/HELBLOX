# Stable releases · maintainer checklist

1. Start from the validated release. Use two numeric components, e.g. 2.6 and tag v2.6. Update version resources, documentation, release notes and changelog. Keep the pinned public key and repository unchanged.
2. Follow [BUILD](BUILD.md). Test the final portable executable with an isolated profile, restart it and verify preferences. Package the matching sources, upstream revision and notices with the portable build.
3. On the trusted signing workstation, run `python sign_release.py notes.json` in the private development checkout. The UTF-8 input has string fields `notes_en` and `notes_fr`. Never commit the signing material. Independently verify the Ed25519 signature over the exact release.json bytes and compare its SHA-256 field to HELBLOX.exe.
4. Scan every public file, nested archive and outgoing commit. Never upload the development archive. Generate SHA256SUMS.txt for the download set. Commit only the reviewed distribution tree and tag the exact commit.
5. Upload HELBLOX.exe, HELBLOX_Portable.zip, HELBLOX-source.zip, HELBLOX-Engine-source.zip, release.json, release.sig and SHA256SUMS.txt to a draft on ryxeii/HELBLOX. Download again and compare every hash before publishing as a stable release. Do not change visibility. Never overwrite an existing version.
6. Verify releases/latest, notification and Later from the preceding version, installation on a disposable copy, offline startup and rollback. Anonymous access requires public visibility; never embed an access token.
