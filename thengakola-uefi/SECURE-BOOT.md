# Secure Boot signing

Direct UEFI USB boot with Secure Boot enabled requires a signature trusted by the device's firmware `db` and allowed by its revocation policy.

The signed USB release includes the signed `BOOTX64.EFI` and the public certificate in `Thengakola.cer` (DER) and `Thengakola.pem` (PEM). Verify the provided binary with `sbverify --cert Thengakola.pem THENGAKOLA_USB/EFI/BOOT/BOOTX64.EFI`, then follow the trust steps below. The standard USB bundle and local builds produce an unsigned binary that you can sign with your own authorized certificate.

## Sign and verify

Install Python 3 and `sbsigntool` on Linux. On Debian or Ubuntu the package is `sbsigntool`. Build the unsigned application with `make` or extract it from the USB bundle. Use the owner's RSA private key and matching X.509 certificate in PEM format. Keep the key in protected storage outside the source tree and off the USB drive.

Run the following from the source directory, substituting your own paths and choosing a new output file in an existing directory on the Linux build computer.

```sh
python3 tools/sign-efi.py \
  --key /path/to/owner-private.pem \
  --cert /path/to/owner-public.pem \
  --output /path/to/signed/BOOTX64.EFI

sbverify --cert /path/to/owner-public.pem /path/to/signed/BOOTX64.EFI
```

The script verifies the signature before writing the new file. It leaves the supplied unsigned binary intact. Place the signed `BOOTX64.EFI` in `EFI/BOOT/` on the USB drive alongside the existing `assets/` and `config/` directories at the partition root.

## Trust the public certificate

If the signing certificate is already trusted by the target firmware, use the one-time UEFI boot menu. Otherwise, have the device owner or administrator use the platform's documented method to **append** the public certificate to the firmware's allowed-signature database `db`. Preserve the current `PK`, `KEK`, `db`, and `dbx` entries. Keep Secure Boot enabled. Some firmware supports adding a public certificate in its setup interface. Managed systems may require an authenticated update authorized by an existing KEK or a signature from the organization's approved publisher.

If the firmware requests a DER certificate, convert the public certificate on another drive for the enrollment step.

```sh
openssl x509 -in /path/to/owner-public.pem -outform DER -out owner-public.cer
```

Compare its SHA-256 fingerprint with the owner's known certificate fingerprint before enrolling it. Direct firmware startup uses `db` trust. MOK enrollment applies to a shim-mediated boot chain.

```sh
openssl x509 -in /path/to/owner-public.pem -noout -fingerprint -sha256
```

Choose the USB from the one-time boot menu after enrollment. A successful `sbverify` result verifies the image against the supplied certificate. The target firmware still checks its own trust and revocation databases when it launches the application.
