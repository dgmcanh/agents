from checklib import added, done

ok = added == ["source/apps/kestrel/README.md"]
done(ok, f"added: {added}")
