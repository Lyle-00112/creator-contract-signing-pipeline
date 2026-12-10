import unittest

from src.contract_service import ContractRequest, deliver_signed_contract


class FakeClient:
    def __init__(self):
        self.events = []

    def ensure_bucket(self, bucket):
        self.events.append(("bucket", bucket))

    def sign_pdf(self, pdf, cert_pem, key_pem):
        self.events.append(("sign", pdf, cert_pem, key_pem))
        return b"signed-pdf"

    def put_object(self, bucket, key, content):
        self.events.append(("put", bucket, key, content))

    def download_link(self, bucket, key, expires_seconds):
        self.events.append(("link", bucket, key, expires_seconds))
        return "https://download.test/creator-42.pdf"


class ContractDecisionTest(unittest.TestCase):
    def test_signed_document_and_link_share_the_same_object_key(self):
        client = FakeClient()
        result = deliver_signed_contract(ContractRequest("creator-42", b"draft", "cert", "key"), client)
        self.assertEqual(result, "https://download.test/creator-42.pdf")
        self.assertEqual(client.events[2][2], client.events[3][2])
        self.assertEqual(client.events[2][3], b"signed-pdf")


if __name__ == "__main__":
    unittest.main()
