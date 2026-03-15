#!/usr/bin/env bash
# Setup Obsidian Vault Writer on cloud-vm
# Run this script on cloud-vm after syncing the project
set -euo pipefail

echo "=== Obsidian Vault Writer — Cloud VM Setup ==="

# 1. Create vault directory structure
echo "Creating vault directories..."
mkdir -p ~/obsidian-vault/{Inbox,Projects,Entities,Concepts,Sessions,Daily,Knowledge,Templates}

# 2. Create venv and install deps
echo "Setting up Python venv..."
cd ~/projects/obsidian_vault_writer
python3 -m venv .venv
.venv/bin/pip install -q pyyaml

# 3. Install obsidian-headless (requires Node 22+)
echo "Checking obsidian-headless..."
if command -v ob &>/dev/null; then
    echo "  ob already installed: $(ob --version 2>/dev/null || echo 'unknown')"
else
    echo "  Installing obsidian-headless..."
    npm install -g obsidian-headless
    echo "  IMPORTANT: Run 'ob login' interactively to authenticate with Obsidian Sync"
    echo "  Then run: ob sync-setup --vault <VAULT_ID> --path ~/obsidian-vault"
fi

# 4. Install systemd service
echo "Installing systemd service..."
sudo cp systemd/obsidian-sync.service /etc/systemd/system/
sudo systemctl daemon-reload

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "  1. Run 'ob login' to authenticate (one-time interactive)"
echo "  2. Run 'ob sync-setup --vault <VAULT_ID> --path ~/obsidian-vault'"
echo "  3. Run 'sudo systemctl enable --now obsidian-sync'"
echo "  4. Verify sync: journalctl -u obsidian-sync -f"
echo "  5. Run backfill: cd ~/projects && .venv/bin/python3 -m obsidian_vault_writer.backfill"
