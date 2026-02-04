#!/bin/bash
# ============================================================
# Grid Framework Lab — Offline Package Prep
# ============================================================
# Run this on Cybertron (or any internet-connected machine)
# to download all Python wheels for air-gapped deployment.
#
# Usage:
#   ./prepare_offline.sh                  # Download for Linux x86_64
#   ./prepare_offline.sh --platform win   # Download for Windows
#   ./prepare_offline.sh --docker         # Build Docker image + save
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHEELS_DIR="$SCRIPT_DIR/wheels"
PLATFORM="${1:-linux}"

echo "╔══════════════════════════════════════════════╗"
echo "║  Grid Framework — Offline Package Builder    ║"
echo "║  Preparing for air-gapped deployment         ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# ── Step 1: Download Python wheels ──
echo "📦 Downloading Python wheels..."
mkdir -p "$WHEELS_DIR"

if [[ "$1" == "--platform" && "$2" == "win" ]]; then
    echo "   Target: Windows x86_64"
    pip download \
        --dest "$WHEELS_DIR" \
        --platform win_amd64 \
        --python-version 312 \
        --only-binary=:all: \
        -r "$SCRIPT_DIR/requirements.txt" 2>/dev/null || \
    pip download \
        --dest "$WHEELS_DIR" \
        -r "$SCRIPT_DIR/requirements.txt"
else
    echo "   Target: Linux x86_64 (manylinux)"
    pip download \
        --dest "$WHEELS_DIR" \
        --platform manylinux2014_x86_64 \
        --python-version 312 \
        --only-binary=:all: \
        -r "$SCRIPT_DIR/requirements.txt" 2>/dev/null || \
    pip download \
        --dest "$WHEELS_DIR" \
        -r "$SCRIPT_DIR/requirements.txt"
fi

WHEEL_COUNT=$(ls -1 "$WHEELS_DIR"/*.whl 2>/dev/null | wc -l)
TOTAL_SIZE=$(du -sh "$WHEELS_DIR" | cut -f1)
echo "   ✅ Downloaded $WHEEL_COUNT wheels ($TOTAL_SIZE)"
echo ""

# ── Step 2: Docker image (optional) ──
if [[ "$1" == "--docker" ]]; then
    echo "🐳 Building Docker image..."
    docker build -t grid-framework-lab:latest "$SCRIPT_DIR"

    echo "💾 Saving Docker image to tarball..."
    docker save grid-framework-lab:latest | gzip > "$SCRIPT_DIR/grid-framework-lab-image.tar.gz"
    IMG_SIZE=$(du -sh "$SCRIPT_DIR/grid-framework-lab-image.tar.gz" | cut -f1)
    echo "   ✅ Image saved ($IMG_SIZE)"
    echo ""
fi

# ── Step 3: Create the transport archive ──
echo "📀 Creating transport archive..."
cd "$SCRIPT_DIR/.."
ARCHIVE_NAME="grid-framework-lab-$(date +%Y%m%d).tar.gz"

# Exclude any __pycache__, .git, etc.
tar -czf "$ARCHIVE_NAME" \
    --exclude='__pycache__' \
    --exclude='.git' \
    --exclude='*.pyc' \
    "$(basename "$SCRIPT_DIR")"

ARCHIVE_SIZE=$(du -sh "$ARCHIVE_NAME" | cut -f1)
echo "   ✅ Archive: $ARCHIVE_NAME ($ARCHIVE_SIZE)"
echo ""

# ── Summary ──
echo "════════════════════════════════════════════════"
echo "  Ready for transport to Mojoverse"
echo ""
echo "  Archive: ../$ARCHIVE_NAME"
echo "  Wheels:  $WHEEL_COUNT packages"
echo ""
echo "  On the lab machine:"
echo "    tar -xzf $ARCHIVE_NAME"
echo "    cd grid-framework-lab"
echo "    pip install --no-index --find-links=./wheels -r requirements.txt"
echo "    python main.py --config configs/confluence.yaml"
echo ""
if [[ "$1" == "--docker" ]]; then
echo "  Or with Docker:"
echo "    docker load < grid-framework-lab-image.tar.gz"
echo "    docker run -p 7861:7861 grid-framework-lab:latest"
fi
echo "════════════════════════════════════════════════"
