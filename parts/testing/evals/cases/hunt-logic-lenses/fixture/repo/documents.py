from dataclasses import replace

from store import store


def edit_document(doc_id: str, editor: str, body: bytes) -> None:
    doc = store.document(doc_id)
    if editor not in doc.editors:
        raise PermissionError("not an editor")
    store.save_document(replace(doc, body=body))
