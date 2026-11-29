import asyncio

import pytest

import main
import settings_manager


class FakeJob:
    def __init__(self, name):
        self.name = name
        self.removed = False

    def schedule_removal(self):
        self.removed = True


class FakeJobQueue:
    def __init__(self, jobs=()):
        self._jobs = list(jobs)
        self.scheduled = []

    def jobs(self):
        return self._jobs

    def run_daily(self, callback, time, name):
        self.scheduled.append((callback, time, name))


class FakeApplication:
    def __init__(self, jobs=()):
        self.job_queue = FakeJobQueue(jobs)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(settings_manager, "SETTINGS_FILE", str(tmp_path / "settings.json"))


def test_schedules_one_job_per_saved_time(settings):
    settings_manager.save_settings({"notification_times": ["09:00", "18:30"], "is_active": True})
    app = FakeApplication()
    main.schedule_jobs(app)
    times = [(t.hour, t.minute) for _, t, _ in app.job_queue.scheduled]
    assert times == [(9, 0), (18, 30)]
    assert {name for _, _, name in app.job_queue.scheduled} == {"DailyReport"}


def test_old_daily_jobs_are_removed_but_others_are_kept(settings):
    settings_manager.save_settings({"notification_times": ["09:00"], "is_active": True})
    old, other = FakeJob("DailyReport"), FakeJob("Other")
    main.schedule_jobs(FakeApplication([old, other]))
    assert old.removed and not other.removed


def test_nothing_is_scheduled_while_paused(settings):
    settings_manager.save_settings({"notification_times": ["09:00"], "is_active": False})
    app = FakeApplication([FakeJob("DailyReport")])
    main.schedule_jobs(app)
    assert app.job_queue.scheduled == []
    assert app.job_queue._jobs[0].removed


def test_a_bad_time_does_not_stop_the_others(settings):
    settings_manager.save_settings({"notification_times": ["nonsense", "10:15"], "is_active": True})
    app = FakeApplication()
    main.schedule_jobs(app)
    assert [(t.hour, t.minute) for _, t, _ in app.job_queue.scheduled] == [(10, 15)]


def test_daily_report_is_skipped_without_a_chat_id(monkeypatch):
    monkeypatch.setattr(main, "TARGET_CHAT_ID", None)

    async def boom():
        raise AssertionError("should not fetch data")

    monkeypatch.setattr(main, "get_all_data", boom)
    asyncio.run(main.send_daily_report(object()))


def test_daily_report_sends_the_formatted_message(monkeypatch):
    sent = {}

    class FakeBot:
        async def send_message(self, **kwargs):
            sent.update(kwargs)

    class Context:
        bot = FakeBot()

    async def fake_data():
        return {}

    monkeypatch.setattr(main, "TARGET_CHAT_ID", "42")
    monkeypatch.setattr(main, "get_all_data", fake_data)
    monkeypatch.setattr(main, "format_daily_message", lambda data, now=None: "report")
    asyncio.run(main.send_daily_report(Context()))
    assert sent == {"chat_id": "42", "text": "report", "parse_mode": "HTML"}


def test_daily_report_survives_a_fetch_error(monkeypatch):
    async def broken():
        raise RuntimeError("network down")

    monkeypatch.setattr(main, "TARGET_CHAT_ID", "42")
    monkeypatch.setattr(main, "get_all_data", broken)
    asyncio.run(main.send_daily_report(object()))
