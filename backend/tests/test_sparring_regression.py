from app.sparring import regression, engine
from app.sparring import rules_dsl as R
import db as dbmod


def test_standard_fixes_keep_known_holes_closed():
    assert regression.reopened_holes() == []


def test_without_fixes_the_holes_exist():
    from app.sparring import attacks
    holes, _, _ = engine.run_referee(attacks.SEED_FRAUDS, [], 30)
    assert regression.MUST_STAY_CLOSED & {h["key"] for h in holes}


def test_nightly_runs_only_for_pro_tenants_with_history():
    s = dbmod.SessionLocal()
    dbmod.create_user_if_not_exists(s, "night_pro", email="np@example.com", plan="PRO")
    dbmod.create_user_if_not_exists(s, "night_free", email="nf@example.com", plan="FREE")
    dbmod.replace_sparring_results(s, "night_pro", [], [])
    dbmod.replace_sparring_results(s, "night_free", [], [])
    # an empty result set leaves no rows, so seed a hole to mark each tenant as having used Sparring
    for uid in ("night_pro", "night_free"):
        s.add(dbmod.Hole(user_id=uid, key="x", title="x", attempts=1, bypasses=1, exposure=1))
    s.commit()
    s.close()

    summary = engine.run_nightly(dbmod.SessionLocal)
    assert summary["failed"] == 0 and summary["tenants"] >= 2

    s = dbmod.SessionLocal()
    assert any(h.key == "misspell" for h in dbmod.list_holes(s, "night_pro"))  # re-run refreshed it
    assert [h.key for h in dbmod.list_holes(s, "night_free")] == ["x"]          # FREE untouched
    s.close()
