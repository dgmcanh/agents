class PushFailed(Exception):
    pass


def push(api, note):
    status = api.put(note["id"], note)
    if status != 200:
        raise PushFailed(status)
