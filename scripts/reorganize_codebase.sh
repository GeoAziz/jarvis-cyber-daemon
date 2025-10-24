#!/bin/bash

# Script to reorganize the JARVIS Cyber Daemon codebase
# This script will restructure the project to have a cleaner organization

echo "🔄 Starting codebase reorganization..."

# Create new directory structure if not exists
mkdir -p nodes/{data,threat,osint,trainer,orchestrator}/{src,config}
mkdir -p scripts/{setup,bootstrap,models}
mkdir -p config

# Move node-specific files to the new structure
for node in data threat osint trainer orchestrator; do
    # Move main node directories
    if [ -d "${node}-node" ]; then
        echo "Moving ${node}-node contents..."
        cp -r "${node}-node/src/"* "nodes/${node}/src/" 2>/dev/null || true
        cp -r "${node}-node/config/"* "nodes/${node}/config/" 2>/dev/null || true
        cp "${node}-node/Dockerfile" "nodes/${node}/" 2>/dev/null || true
        cp "${node}-node/requirements.txt" "nodes/${node}/" 2>/dev/null || true
    fi

    # Move from scripts subdirectories
    if [ -d "scripts/${node}-node" ]; then
        echo "Moving scripts/${node}-node contents..."
        cp -r "scripts/${node}-node/src/"* "nodes/${node}/src/" 2>/dev/null || true
        cp "scripts/${node}-node/Dockerfile" "nodes/${node}/" 2>/dev/null || true
    fi
done

# Move and organize scripts
echo "Organizing scripts..."
mv scripts/bootstrap_*.sh scripts/bootstrap/ 2>/dev/null || true
mv scripts/setup_*.sh scripts/setup/ 2>/dev/null || true
mv scripts/init_models.sh scripts/models/ 2>/dev/null || true

# Update docker-compose.yml paths
echo "Updating docker-compose.yml paths..."
if [ -f "docker-compose.yml" ]; then
    sed -i 's/\(context: \)[^/]*node/\1nodes\/data/g' docker-compose.yml
    sed -i 's/-node\//.\/nodes\//g' docker-compose.yml
fi

# Create .gitkeep files to preserve empty directories
find . -type d -empty -exec touch {}/.gitkeep \;

echo "✅ Codebase reorganization complete!"
echo "
New structure created:
- /nodes/          : All node-specific code
- /scripts/setup   : Node setup scripts
- /scripts/bootstrap: System bootstrap scripts
- /scripts/models  : Model management scripts
- /config/         : Configuration files

Please review the changes and update any remaining path references in your code.
"

# Optional: Clean up old directories after manual verification
echo "To clean up old directories after verification, run:"
echo "rm -rf *-node/ scripts/*-node/"