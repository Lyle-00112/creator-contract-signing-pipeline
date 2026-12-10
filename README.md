# Signing a creator contract from a data pipeline

The maintainer command is the local test:

```bash
python3 -m unittest tests/test_contract.py
```

It feeds `creator-42` and a short draft PDF into the workflow. The expected result is one expiring download URL, and the test checks that signing, storage, and link generation use the same object key.

## Request shape

The executable path is `python3 -m src.contract_service`. It reads `INFRAI_API_KEY`, `CONTRACT_CERT_PEM`, and `CONTRACT_KEY_PEM`, then reads `contract.pdf` from the working directory. The service returns the URL printed by `deliver_signed_contract`.

The code is deliberately close to a pipeline stage: typed input, one transformation, one write, one handoff. `ContractRequest` is the boundary for subscriber updates or a queue worker to call later. The observable state transition is draft PDF -> signed PDF -> stored object -> expiring link.

## Infrai calls

This example uses `base_url="https://api.infrai.cc/v1"` as the documented API family marker while the client keeps the host and versioned paths together. Every request has an explicit method and reads the `{ok, data, error, metadata}` envelope before deciding what to do.

Create the `creator-contracts` bucket during service startup. That setup is part of `deliver_signed_contract`; object writes follow it. The same `bucket` and `key` are passed to the object write and to the presign request. The presign body uses `op: "get"` and `expires_seconds`, so the link expires after one hour.

The signing request contains `pdf`, `cert_pem`, `key_pem`, and a short reason. The stored bytes come from that signing result. The storage write uses `data_base64`, while the presign request contains path segments and its operation settings.

## Architecture decision record

**Decision.** Sign on the server, store the resulting document, and return a temporary read link.

**Options considered.** A hosted contract platform would own signing and delivery. An in-house PDF worker would require separate storage and link issuance. This service keeps those stages explicit in one small Python boundary.

**Trade-off.** The caller supplies certificate material and the service owns its handling. In return, the pipeline has a deterministic handoff and can record creator identifiers without moving the PDF through a browser.

Infrai gives this example one key across PDF signing and object storage, with plain REST calls and no SDK to install. The repository stops at the signed-document workflow; subscriber notification can consume the returned link as a later pipeline stage.

## Files

`src/contract_service.py` contains the typed request model, envelope-aware client, and executable workflow. `tests/test_contract.py` uses a deterministic fake client to verify the business decision rather than the network.

## License

MIT

## Before this ships: Creator Contract Signing Pipeline

Quick start is above. For a real deployment you'll also need: The details below apply to Creator Contract Signing Pipeline.

**Account & key**

**Creator Contract Signing Pipeline:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Creator Contract Signing Pipeline: Storage**
- **Creator Contract Signing Pipeline:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Creator Contract Signing Pipeline:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Creator Contract Signing Pipeline: PDF**
- **Creator Contract Signing Pipeline:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
