#!/usr/bin/env bash
set -euo pipefail

# Simple helper to create a local CA and node certificates for development/testing.
# Output files are written to ./secrets/dev-certs

OUT_DIR=./secrets/dev-certs
mkdir -p "$OUT_DIR"

echo "Generating dev CA..."
openssl genrsa -out "$OUT_DIR/ca.key" 4096
openssl req -x509 -new -nodes -key "$OUT_DIR/ca.key" -sha256 -days 3650 -subj "/CN=jarvis-dev-ca" -out "$OUT_DIR/ca.crt"

echo "Generating node key and CSR..."
openssl genrsa -out "$OUT_DIR/node.key" 2048
openssl req -new -key "$OUT_DIR/node.key" -subj "/CN=jarvis-node" -out "$OUT_DIR/node.csr"

echo "Signing node certificate with CA..."
openssl x509 -req -in "$OUT_DIR/node.csr" -CA "$OUT_DIR/ca.crt" -CAkey "$OUT_DIR/ca.key" -CAcreateserial -out "$OUT_DIR/node.crt" -days 365 -sha256

echo "Dev certs created in $OUT_DIR"
echo "Use node.crt, node.key, and ca.crt for mounting into containers during local dev."
