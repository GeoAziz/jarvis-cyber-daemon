#!/bin/bash
set -e

echo "🚀 Bootstrapping Storage for Super Jarvis..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
  echo "❌ Please run as root (sudo)"
  exit 1
fi

# Create main storage directory
STORAGE_PATH="/mnt/jarvis_core"
echo "📁 Creating storage directory at ${STORAGE_PATH}..."
mkdir -p "${STORAGE_PATH}"
chmod 755 "${STORAGE_PATH}"

# Create subdirectories for each service
for dir in redis minio mongodb prometheus grafana logs models datasets; do
    mkdir -p "${STORAGE_PATH}/${dir}"
    chmod 755 "${STORAGE_PATH}/${dir}"
done

# Set ownership (assuming docker group exists)
chown -R root:docker "${STORAGE_PATH}"

# Create symbolic links if needed
ln -sf "${STORAGE_PATH}/models" ./models
ln -sf "${STORAGE_PATH}/datasets" ./datasets

echo "✅ Storage bootstrap complete! Directory structure:"
tree -L 2 "${STORAGE_PATH}"