from core import Monitor
from data import FRAMES
m = Monitor()
for f in FRAMES: m.add(*f)
rules = [a["rule"] for a in m.alerts()]
def test_truck_logged(): assert m.search("truck")[0]["zone"] == "Main Gate"
def test_two_entries(): assert sum(r["activity"] == "entering" for r in m.search("truck", "blue")) == 2
def test_alerts():
    for r in ["Repeat entry","Restricted area","Low altitude","Night loitering","Fire or emergency"]: assert r in rules
def test_single_night_frame_is_not_loitering():
    x = Monitor(); x.add(*FRAMES[12]); assert not x.alerts()
def test_daytime_walk_is_quiet():
    x = Monitor(); x.add(*FRAMES[1]); assert not x.alerts()
def test_answer(): assert "2 of them entries" in m.ask("How many times did the blue truck enter?")[0]
