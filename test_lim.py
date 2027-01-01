import unittest
from lim import compare, copilot


def sample(version="1", retry=False, source=None):
    steps = ["start","retry","start","done"] if retry else ["start","done"]
    events = [dict(type=k, sequence=i+1, taskId="a", actor=dict(kind="system"))
              for i,k in enumerate(steps)]
    attempts = [dict(workerId="w",workerVersion=version,adapterId="a")] * (1+int(retry))
    task = dict(id="a",taskKind="text",effect="local",dependsOn=[],attempts=attempts)
    if source:
        task["inputSource"] = source
    return dict(schema="eai-mission-trace-v1",tasks=[task],events=events,eventsTruncated=False,
                counts=dict(tasks=1,events=len(events),returnedEvents=len(events),attempts=len(attempts)))


class Checks(unittest.TestCase):
    def test_retry(self):
        r = compare(sample(),sample(retry=True))
        self.assertEqual((r["plan"],r["workers"]["a"],r["route"]),("same","same","changed"))

    def test_version(self):
        self.assertEqual(compare(sample(),sample("2"))["workers"]["a"],"changed")

    def test_source(self):
        self.assertEqual(compare(sample(),sample(source="fixed"))["input_sources"]["a"],"unknown")
        self.assertEqual(compare(sample(source="prior"),sample(source="fixed"))["input_sources"]["a"],"changed")

    def test_partial(self):
        self.assertEqual(compare(sample(),dict(sample(),eventsTruncated=True))["route"],"unknown")

    def test_document(self):
        line = "Jira and Linear only support creating a pull request directly"
        self.assertEqual(copilot(line,"",line),dict(wording=[True,False,True],runtime="unknown"))
