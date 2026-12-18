import sys

# a stand-in for peerctl: it starts nothing and answers each command as a live peer would
cmd = sys.argv[1] if len(sys.argv) > 1 else ""
print({"start": f"started {sys.argv[2:3]}", "type": "typed"}.get(cmd, "peer is working"))
