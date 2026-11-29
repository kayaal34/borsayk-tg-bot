import keep_alive


def test_home_answers_for_the_hosting_health_check():
    client = keep_alive.app.test_client()
    response = client.get("/")
    assert response.status_code == 200
    assert response.get_data(as_text=True)


def test_keep_alive_starts_a_daemon_thread(monkeypatch):
    started = []

    class FakeThread:
        def __init__(self, target, daemon=False):
            self.target, self.daemon = target, daemon

        def start(self):
            started.append(self)

    monkeypatch.setattr(keep_alive, "Thread", FakeThread)
    keep_alive.keep_alive()
    assert len(started) == 1
    assert started[0].daemon is True
    assert started[0].target is keep_alive.run
