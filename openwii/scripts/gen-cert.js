'use strict';

/**
 * Self-signed cert generator.
 *
 * Why this exists: DeviceOrientationEvent.requestPermission() only resolves in a
 * secure context. `http://192.168.x.x` is NOT a secure context, so a plain-HTTP
 * LAN server can never read the phone's IMU. HTTPS with a self-signed cert is —
 * you just have to click through the browser warning once on the phone.
 */

const { X509Certificate, createPrivateKey, randomUUID } = require('crypto');
const fs = require('fs');
const path = require('path');
const os = require('os');

const CERT_DIR = path.join(__dirname, '..', 'certs');
const KEY_PATH = path.join(CERT_DIR, 'key.pem');
const CRT_PATH = path.join(CERT_DIR, 'cert.pem');

/** Every non-internal IPv4 address, so the cert covers whichever LAN IP is live. */
function localAddresses() {
  const out = [];
  for (const ifaces of Object.values(os.networkInterfaces())) {
    for (const iface of ifaces || []) {
      if (iface.family === 'IPv4' && !iface.internal) out.push(iface.address);
    }
  }
  return out;
}

function readCertificate(ips) {
  try {
    const key = fs.readFileSync(KEY_PATH);
    const cert = fs.readFileSync(CRT_PATH);
    const x509 = new X509Certificate(cert);
    const now = Date.now();
    if (Date.parse(x509.validFrom) > now || Date.parse(x509.validTo) <= now) return null;
    if (!x509.checkHost('localhost') || !x509.checkIP('127.0.0.1')
        || !ips.every(ip => x509.checkIP(ip))) return null;
    if (!x509.checkPrivateKey(createPrivateKey(key))) return null;
    return { key, cert };
  } catch {
    return null;
  }
}

function writeCertificateFile(target, contents) {
  const temp = target + '.' + randomUUID() + '.tmp';
  try {
    fs.writeFileSync(temp, contents, { flag: 'wx', mode: 0o600 });
    fs.renameSync(temp, target);
  } finally {
    fs.rmSync(temp, { force: true });
  }
}

function ensureCert({ quiet = false } = {}) {
  const ips = localAddresses();
  const existing = readCertificate(ips);
  if (existing) return existing;

  try {
    fs.mkdirSync(CERT_DIR, { recursive: true });
    const tls = require('./android-tls').createLocalCertificate(ips);
    writeCertificateFile(KEY_PATH, tls.key);
    writeCertificateFile(CRT_PATH, tls.cert);
    if (!quiet) console.log('[cert] generated HTTPS certificate for', ['localhost', ...ips].join(', '));
    return tls;
  } catch (error) {
    if (!quiet) {
      console.error('[cert] Could not generate HTTPS certificate. Starting in HTTP mode.');
      console.error('[cert]', error.message);
    }
    return null;
  }
}

module.exports = { ensureCert, localAddresses, CERT_DIR };

if (require.main === module) ensureCert();
