'use strict';

const fs = require('fs');
const path = require('path');
const { generateKeyPairSync, randomBytes, X509Certificate } = require('crypto');
const { pki, md } = require('node-forge');

function keyPair() {
  return generateKeyPairSync('rsa', {
    modulusLength: 2048,
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
  });
}

function certificate(publicKey, name, days) {
  const cert = pki.createCertificate();
  cert.publicKey = pki.publicKeyFromPem(publicKey);
  cert.serialNumber = '01' + randomBytes(16).toString('hex');
  cert.validity.notBefore = new Date(Date.now() - 86400000);
  cert.validity.notAfter = new Date(Date.now() + days * 86400000);
  cert.setSubject([{ name: 'commonName', value: name }]);
  return cert;
}

function serverExtensions(ips) {
  return [
    { name: 'basicConstraints', cA: false, critical: true },
    { name: 'keyUsage', digitalSignature: true, keyEncipherment: true, critical: true },
    { name: 'extKeyUsage', serverAuth: true },
    { name: 'subjectAltName', altNames: [
      { type: 2, value: 'localhost' },
      ...['127.0.0.1', ...ips].map((ip) => ({ type: 7, ip })),
    ] },
  ];
}

function createLocalCertificate(ips) {
  const keys = keyPair();
  const cert = certificate(keys.publicKey, 'openwii.local', 365);
  cert.setIssuer(cert.subject.attributes);
  cert.setExtensions(serverExtensions(ips));
  cert.sign(pki.privateKeyFromPem(keys.privateKey), md.sha256.create());
  return { key: keys.privateKey, cert: pki.certificateToPem(cert) };
}

function createIdentity(stateDir) {
  const rootPath = path.join(stateDir, 'identity.json');
  const downloadPath = path.join(stateDir, 'OpenWii-LAN-CA.crt');
  let root;
  if (fs.existsSync(rootPath)) root = JSON.parse(fs.readFileSync(rootPath, 'utf8'));
  if (!root || Date.parse(new X509Certificate(root.cert).validTo) < Date.now() + 32 * 86400000) {
    const keys = keyPair();
    const ca = certificate(keys.publicKey, 'OpenWii LAN ' + randomBytes(4).toString('hex'), 3650);
    ca.setIssuer(ca.subject.attributes);
    ca.setExtensions([
      { name: 'basicConstraints', cA: true, critical: true, pathLenConstraint: 0 },
      { name: 'keyUsage', keyCertSign: true, cRLSign: true, critical: true },
      { name: 'subjectKeyIdentifier' },
    ]);
    ca.sign(pki.privateKeyFromPem(keys.privateKey), md.sha256.create());
    root = { key: keys.privateKey, cert: pki.certificateToPem(ca) };
    fs.writeFileSync(rootPath + '.tmp', JSON.stringify(root), { mode: 0o600 });
    fs.renameSync(rootPath + '.tmp', rootPath);
  }
  fs.writeFileSync(downloadPath, root.cert);
  const issuer = pki.certificateFromPem(root.cert);
  const signingKey = pki.privateKeyFromPem(root.key);
  const leaf = keyPair();

  return {
    downloadPath,
    issue(ips) {
      const cert = certificate(leaf.publicKey, 'OpenWii LAN', 30);
      cert.setIssuer(issuer.subject.attributes);
      cert.setExtensions(serverExtensions(ips));
      cert.sign(signingKey, md.sha256.create());
      return { key: leaf.privateKey, cert: pki.certificateToPem(cert) + root.cert };
    },
  };
}

module.exports = { createIdentity, createLocalCertificate };
