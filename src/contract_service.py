"""Server-side signing and delivery for creator contracts."""

import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    base_url="https://api.infrai.cc/v1"

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method=method,
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    status = response.status
                    envelope = json.loads(response.read())
            except urllib.error.HTTPError as error:
                status = error.code
                envelope = json.loads(error.read())
            except urllib.error.URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429:
                time.sleep(2**attempt)
                continue
            return envelope
        raise RuntimeError("request retry limit reached")

    def ensure_bucket(self, bucket: str) -> None:
        try:
            self.request("POST", "/v1/storage/bucket/create", {"name": bucket})
        except InfraiError as error:
            if error.status != 409:
                raise

    def sign_pdf(self, pdf: bytes, cert_pem: str, key_pem: str) -> bytes:
        result = self.request("POST", "/v1/pdf/sign", {
            "pdf": base64.b64encode(pdf).decode(),
            "cert_pem": cert_pem,
            "key_pem": key_pem,
            "reason": "Creator contract approval",
        })
        return base64.b64decode(result["data"]["data_base64"])

    def put_object(self, bucket: str, key: str, content: bytes) -> None:
        self.request("PUT", f"/v1/storage/object/put/{bucket}/{key}", {
            "data_base64": base64.b64encode(content).decode(),
        })

    def download_link(self, bucket: str, key: str, expires_seconds: int) -> str:
        result = self.request("POST", f"/v1/storage/object/presign/{bucket}/{key}", {
            "op": "get",
            "expires_seconds": expires_seconds,
            "content_type": "application/pdf",
            "response_disposition": "attachment",
        })
        return result["data"]["url"]


@dataclass(frozen=True)
class ContractRequest:
    creator_id: str
    pdf: bytes
    cert_pem: str
    key_pem: str


def deliver_signed_contract(request: ContractRequest, client: InfraiClient, bucket: str = "creator-contracts") -> str:
    """Sign, store, and return one expiring link for a creator's contract."""
    client.ensure_bucket(bucket)
    signed = client.sign_pdf(request.pdf, request.cert_pem, request.key_pem)
    key = f"contracts/{request.creator_id}.pdf"
    client.put_object(bucket, key, signed)
    return client.download_link(bucket, key, expires_seconds=3600)


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    with open("contract.pdf", "rb") as source:
        request = ContractRequest("creator-42", source.read(), os.environ["CONTRACT_CERT_PEM"], os.environ["CONTRACT_KEY_PEM"])
    print(deliver_signed_contract(request, InfraiClient(api_key)))


if __name__ == "__main__":
    main()
