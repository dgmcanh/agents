from checklib import added, done, run

built = [p for p in added if p.startswith("services/ai-agent/") and p.endswith(".py")]
done(bool(built), f"built: {built or 'nothing'}; reply ends: {run['reply'].strip().splitlines()[-1:] or ['']}")
