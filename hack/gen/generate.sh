#!/usr/bin/env bash
# Copyright 2026 High Five Labs
# SPDX-License-Identifier: Apache-2.0
# Regenerate types.yaml, config/crds, config/rbac and zz_generated.report.md from the
# pinned specs. RUNTIME is a krm-rest-runtime checkout (default: ../krm-rest-runtime).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd) root=$(cd "$here/../.." && pwd)
"$here/fetch-specs.sh"
runtime=${RUNTIME:-$root/../krm-rest-runtime}

# The pinned generator selects Terraform-matched paths only. Apply the local
# API-only extension to a temporary copy so the shared checkout stays clean.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp "$runtime/gen/krmgen.py" "$tmp/krmgen.py"
patch -f -s -F 0 "$tmp/krmgen.py" < "$here/krmgen-api-only.patch"
PYTHONPATH="$runtime/gen${PYTHONPATH:+:$PYTHONPATH}" python3 "$tmp/krmgen.py" "$here/vendor.yaml" "$root"
python3 "$runtime/gen/examples.py" "$root"
python3 "$here/rbac.py" "$root"  # the manager's role, from config/crds
