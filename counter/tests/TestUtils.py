# SPDX-FileCopyrightText: 2026 SAV Innovations, Inc.
# SPDX-License-Identifier: Apache-2.0
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
APP_DIR = REPO_DIR / "counter"
ENV_NAME = "CounterPort"
WINDOW_TESTS_VAR = "COUNTER_WINDOW_TESTS"
DATA_DIR_VAR = "COUNTER_DATA_DIR"
TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="CounterTestData-"))

os.environ[DATA_DIR_VAR] = str(TEST_DATA_DIR)
atexit.register(shutil.rmtree, TEST_DATA_DIR, True)


def addAppToPath():
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))


def oldStyleIds(layout):
    # The col1, col2 numbering of steps 4 to 7, for tests whose fields refer to each other by ID before the layout exists. From step 8 new IDs are unique (#18).
    import Columns as cl
    numbers = list(map(lambda x: int(x.group(1)), filter(None, map(cl.NEW_ID_PATTERN.fullmatch, cl.everyId(layout)))))
    ret = cl.NEW_ID.format(number=max(numbers, default=0) + 1)
    return ret


def newDataDir():
    ret = Path(tempfile.mkdtemp(dir=TEST_DATA_DIR))
    return ret


def sessionEntry(sessionId="20260101-000000-AAAA", operator="Dummy Operator", values=None):
    ret = {"id": sessionId, "start": "2026-01-01 00:00:00", "operator": operator, "profile": None, "appVersion": "test", "values": values or {}}
    return ret
