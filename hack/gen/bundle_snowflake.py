# Copyright 2026 High Five Labs
# SPDX-License-Identifier: Apache-2.0
"""Merge snowflake-rest-api-specs/specifications/*.yaml into one OpenAPI file.

Each file's components are renamed <stem>.<name>, and refs between files are
rewritten to point inside the bundle. Usage: bundle_snowflake.py <dir> <out.json>
"""
import glob, json, os, re, sys

import yaml

src, out = sys.argv[1], sys.argv[2]
bundle = {"openapi": "3.0.0", "info": {"title": "Snowflake REST APIs (bundled)", "version": "bundle"},
          "paths": {}, "components": {}}


def fix(node, stem):
    if isinstance(node, dict):
        r = node.get("$ref")
        if isinstance(r, str):
            f, _, frag = r.partition("#")
            s = os.path.splitext(os.path.basename(f))[0] if f else stem
            m = re.match(r"/components/([^/]+)/(.+)", frag)
            if m:
                node = dict(node, **{"$ref": f"#/components/{m.group(1)}/{s}.{m.group(2)}"})
        return {k: fix(v, stem) for k, v in node.items()}
    if isinstance(node, list):
        return [fix(v, stem) for v in node]
    return node


for p in sorted(glob.glob(os.path.join(src, "*.yaml"))):
    stem = os.path.splitext(os.path.basename(p))[0]
    d = yaml.safe_load(open(p)) or {}
    for path, ops in (d.get("paths") or {}).items():
        bundle["paths"][path] = fix(ops, stem)
    for kind, items in (d.get("components") or {}).items():
        for name, v in (items or {}).items():
            bundle["components"].setdefault(kind, {})[f"{stem}.{name}"] = fix(v, stem)

# The service-function create operation names its discriminator's base schema.
# Use the concrete subtype so its service, endpoint and path are writable.
function_path = "/api/v2/databases/{database}/schemas/{schema}/functions"
function_body = bundle["paths"][function_path]["post"]["requestBody"]["content"]["application/json"]
schemas = bundle["components"]["schemas"]
function_base = schemas["function.Function"]
service_function = function_base["discriminator"]["mapping"]["service-function"]
function_body["schema"] = fix({"$ref": service_function}, "function")
for field in ("created_on", "signature", "language", "body"):
    function_base["properties"][field]["readOnly"] = True

# Read and delete need a signature made from the argument types. Require those
# types explicitly so a server default cannot change the identity template.
arg_schema = schemas["function.FunctionArgument"]
arg_schema["properties"]["datatype"].pop("default", None)
arg_schema["required"] = ["name", "datatype"]

# The notification hook lists its variants in a discriminator without a
# union. Expose the email and queue fields through the shared hook. The
# webhook URL can carry a credential and needs separate handling.
notification_prefix = "notification-integration."
hook = schemas[notification_prefix + "NotificationHook"]
hook["discriminator"]["mapping"].pop("WEBHOOK", None)
hook["properties"]["type"]["enum"] = [
    kind for kind in hook["properties"]["type"]["enum"] if kind != "WEBHOOK"
]
hook["oneOf"] = [
    {"$ref": "#/components/schemas/" + notification_prefix + variant}
    for kind, variant in hook["discriminator"]["mapping"].items()
]

json.dump(bundle, open(out, "w"), default=str)
print(len(bundle["paths"]), "paths")
