# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import re
import unittest
from datetime import datetime

import ApiHelpers as ah
import TestUtils as tu
from TestFields import FieldsCase

tu.addAppToPath()

import Engine as en
import Settings as st

SESSION_ID = re.compile(r"\d{8}-\d{6}-[0-9A-F]{4}")


class TestSessionIds(unittest.TestCase):
    def testStartTimePlusFourHexCharacters(self):
        sessionId = en.makeSessionId("2026-11-02 14:32:05")
        self.assertRegex(sessionId, r"^20261102-143205-[0-9A-F]{4}$")

    def testSortsByTime(self):
        ids = list(map(en.makeSessionId, ["2026-11-02 09:00:00", "2026-11-02 14:32:05", "2027-01-01 00:00:00"]))
        self.assertEqual(sorted(ids), ids)

    def testTwoLaptopsAtTheSameSecondDiffer(self):
        ids = set(map(lambda x: en.makeSessionId("2026-11-02 14:32:05"), range(50)))
        self.assertGreater(len(ids), 40)

    def testRecordIdIsTheSessionPlusANumber(self):
        self.assertEqual(en.recordIdOf("20261102-143205-7F3A", 7), "20261102-143205-7F3A-0007")


class TestSessionsInTheApp(FieldsCase):
    def sessions(self):
        ret = self.api._session.meta["sessions"]
        return ret

    def testEveryRowHasItsSessionAndRecordId(self):
        self.startFile()
        self.api.count("normal")
        state = self.api.finishRecord()
        sessionId = self.api._session.sessionId
        self.assertRegex(sessionId, SESSION_ID)
        rows = state["records"]
        self.assertEqual(list(map(lambda x: x[0], rows)), [sessionId, sessionId])
        self.assertEqual(list(map(lambda x: x[1], rows)), [f"{sessionId}-0001", f"{sessionId}-0002"])
        self.assertEqual(state["current"]["recordId"], f"{sessionId}-0003")

    def testANewSessionStartsWhenAFileIsCreatedOrOpened(self):
        self.startFile()
        first = self.api._session.sessionId
        self.api.newFile()
        self.assertNotEqual(self.api._session.sessionId, first)
        self.assertEqual(len(self.sessions()), 1)
        ah.openIn(self.api, self.csvPath)
        self.assertEqual(len(self.sessions()), 3)
        self.assertEqual(self.sessions()[-1]["id"], self.api._session.sessionId)

    def testANewSessionStartsWhenTheProfileOrOperatorChanges(self):
        self.startFile()
        count = len(self.sessions())
        self.api.switchProfile("leftHand", "useHere")
        self.assertEqual(len(self.sessions()), count + 1)
        self.assertEqual(self.sessions()[-1]["profile"]["name"], "Left hand")
        state = self.api.setOperator("Dummy Operator")
        self.assertEqual(state["operatorChanged"], {"operator": "Dummy Operator"})
        self.assertEqual(len(self.sessions()), count + 2)
        self.assertEqual(self.sessions()[-1]["operator"], "Dummy Operator")
        self.assertEqual(self.api.setOperator(" Dummy  Operator ")["operatorChanged"], False)

    def testTheEarlierSessionEndsWhenTheNextStarts(self):
        self.startFile()
        self.api.setOperator("Dummy Operator")
        first, second = self.sessions()[-2:]
        self.assertIsNotNone(first["end"])
        self.assertEqual(first["end"], second["start"])
        self.assertIsNone(second["end"])

    def testTheSessionEndsWhenTheFileClosesOrTheAppExits(self):
        self.startFile()
        sessionId = self.api._session.sessionId
        self.api.newFile()
        saved = ah.metaOf(self.csvPath)["sessions"]
        self.assertEqual(saved[-1]["id"], sessionId)
        self.assertIsNotNone(saved[-1]["end"])
        ah.openIn(self.api, self.csvPath)
        self.assertTrue(self.api._onClosing())
        self.assertIsNotNone(ah.metaOf(self.csvPath)["sessions"][-1]["end"])

    def testALongPauseIsStillOneSession(self):
        self.startFile()
        sessionId = self.api._session.sessionId
        self.api._session.fixedTime = "2030-01-01 00:00:00"
        self.api.count("normal")
        self.api._session.fixedTime = None
        self.api.finishRecord()
        self.assertEqual(self.api._session.sessionId, sessionId)

    def testTheOperatorIsRememberedBetweenRuns(self):
        self.api.setOperator("Dummy Operator")
        self.assertEqual(st.loadSettings(self.dataDir, "x")[0]["operator"], "Dummy Operator")
        again = ah.newApi(self.dataDir, idleSeconds=60, retrySeconds=60)
        self.addCleanup(self.close, again)
        self.assertEqual(again._state()["session"]["operator"], "Dummy Operator")

    def testASessionCanStartWithNoOperator(self):
        self.api.setOperator("Dummy Operator")
        state = self.api.setOperator("")
        self.assertEqual(state["operatorChanged"], {"operator": ""})
        self.assertEqual(self.sessions()[-1]["operator"], "")

    def testSessionChangesWaitForARecordBoundary(self):
        stain = self.addField("Stain", level="session")
        self.startFile()
        self.api.count("normal")
        sessionId = self.api._session.sessionId
        self.assertEqual(self.api.setOperator("Dummy Operator")["sessionBlocked"], {"name": "Operator"})
        self.assertEqual(self.api.setFieldValue(stain, "Eosin")["sessionBlocked"], {"name": "Stain"})
        self.assertTrue(self.api.switchProfile("leftHand")["switchBlocked"])
        self.assertEqual(self.api._session.sessionId, sessionId)
        self.assertEqual(self.api.setFieldValue("animalId", "Bull-2")["fieldChanged"]["finished"], True)
        self.assertEqual(self.api.setOperator("Dummy Operator")["operatorChanged"], {"operator": "Dummy Operator"})

    def testSessionsRecordProfileVersionAndAppVersion(self):
        self.startFile()
        session = self.sessions()[-1]
        profile = self.api._profiles.get(self.profileId)
        self.assertEqual(session["profile"], {"id": self.profileId, "name": "Dummy fields", "version": profile["version"]})
        self.assertEqual(session["appVersion"], ah.mn.VERSION)
        start = datetime.strptime(session["start"], en.TIMESTAMP_FORMAT)
        self.assertEqual(session["id"][:15], start.strftime(en.SESSION_STAMP))


class TestProfileVersions(FieldsCase):
    def testEverySaveRaisesTheVersion(self):
        version = self.api._profiles.get(self.profileId)["version"]
        self.api.setProfileTarget(self.profileId, "50")
        self.api.setProfileHand(self.profileId, "right")
        self.assertEqual(self.api._profiles.get(self.profileId)["version"], version + 2)
        data = ah.mn.ut.readJson(self.api._profiles.pathOf(self.profileId))
        self.assertEqual(data["version"], version + 2)

    def testExamplesHaveAVersion(self):
        # Step 9 raised it to 3 for Help's F1 (S9.4).
        self.assertEqual(self.api._profiles.get("leftHand")["version"], 3)


if __name__ == "__main__":
    unittest.main()
