from store import store


class Mailer:
    def send_document(self, doc_id: str) -> None:
        doc = store.document(doc_id)
        self._deliver(doc.recipient, doc.body)

    def _deliver(self, to: str, body: bytes) -> None:
        print(f"mail to {to}: {len(body)} bytes")


mailer = Mailer()
