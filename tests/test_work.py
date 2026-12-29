import threading

from safari_ui import App, Reader, Screen
from safari_ui.testing import Robot


class Slow(Screen):
    title = "Slow"

    def __init__(self):
        self.gate = threading.Event()
        self.got = []

    def begin(self, result="done", failed=None):
        def job():
            self.gate.wait(5)
            if isinstance(result, Exception):
                raise result
            return result

        self.work("Fetching", job, self.got.append, failed)


def start(**how):
    slow = Slow()
    app = App("T", Reader("Root", ""))
    app.open(slow)
    slow.begin(**how)
    return Robot(app), slow


def test_the_screen_stays_alive_while_working():
    robot, slow = start()
    assert robot.lines[22] == "Fetching..."
    robot.press("f9", "f9", "x")
    assert slow.got == []
    slow.gate.set()
    robot.wait()
    assert slow.got == ["done"]
    assert robot.lines[22] == ""


def test_errors_are_shown_or_handed_over():
    robot, slow = start(result=ValueError("no carrier"))
    slow.gate.set()
    robot.wait()
    assert robot.lines[22] == "no carrier"
    errors = []
    robot, slow = start(result=ValueError("x"), failed=errors.append)
    slow.gate.set()
    robot.wait()
    assert [str(error) for error in errors] == ["x"]


def test_leaving_the_screen_drops_the_result():
    robot, slow = start()
    robot.press("esc")
    slow.gate.set()
    for thread in threading.enumerate():
        if thread.daemon and thread is not threading.current_thread():
            thread.join(0.2)
    robot.app.collect()
    assert slow.got == []


def test_one_job_at_a_time():
    robot, slow = start()
    slow.begin()
    assert robot.lines[22] == "Still busy: Fetching"
    slow.gate.set()
    robot.wait()
    assert slow.got == ["done"]


def test_a_job_may_close_its_screen_while_help_is_open():
    """Found by the monkey: F1 while a post was being published."""
    slow, got = Slow(), []
    app = App("T", Reader("Root", ""))
    app.open(slow, got.append)
    robot = Robot(app)
    slow.work("Publishing", lambda: "made", lambda made: slow.close(made))
    robot.press("f1")
    robot.wait()
    assert got == ["made"]
    assert robot.lines[0].startswith(" Root")


def test_a_launched_app_can_work_too():
    host, slow = App("Host", Reader("H", "")), Slow()
    guest = App("Guest", slow)
    woken = []
    host.wake = lambda: woken.append(True)
    host.launch(guest)
    slow.begin()
    slow.gate.set()
    Robot(host).wait()
    assert slow.got == ["done"]
    assert woken
