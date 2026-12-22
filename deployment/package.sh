#!/bin/bash
# Reproduce a self-contained source distribution from the committed revision.
set -euo pipefail
cd "$(dirname "$0")/.."
name="TrendRadar-macOS-$(git rev-parse --short HEAD).tar.gz"
git archive --format=tar.gz --prefix=TrendRadar/ --output="$name" HEAD \
    LICENSE deployment config trendradar mcp_server pyproject.toml uv.lock \
    version version_configs version_mcp AGENTS.md README.md README-EN.md
shasum -a 256 "$name"
