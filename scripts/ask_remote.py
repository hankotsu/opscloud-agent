"""Llama a la Function URL del orquestador (auth AWS_IAM) firmando con SigV4 tus credenciales locales.

    python scripts/ask_remote.py "$(terraform -chdir=infra/terraform output -raw orchestrator_url)" \
        "¿Qué recursos de PROD no cumplen su política de respaldo?"
"""

from __future__ import annotations

import json
import sys
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


def main() -> None:
    url, question = sys.argv[1].rstrip("/") + "/v1/agent/run", sys.argv[2]
    session = boto3.Session()
    body = json.dumps({"question": question})
    req = AWSRequest(method="POST", url=url, data=body, headers={"Content-Type": "application/json"})
    SigV4Auth(session.get_credentials(), "lambda", session.region_name or "us-east-2").add_auth(req)
    if not url.startswith("https://"):
        sys.exit("La Function URL debe ser https://")
    r = urllib.request.Request(url, data=body.encode(), headers=dict(req.headers), method="POST")  # noqa: S310
    with urllib.request.urlopen(r, timeout=120) as resp:  # noqa: S310
        res = json.loads(resp.read())
    print(res["answer"])
    print(f"\nverificado={res['verified']} tier={res['tier']} pasos={res['steps']} latencia={res['latency_ms']} ms")


if __name__ == "__main__":
    main()
