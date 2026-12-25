import sqlite3
import numpy as np

from datetime import datetime
from enum import StrEnum

from utils.utils import hasDaysPassed
from utils.discordUtils import getMessage

import globals

class Tables(StrEnum):
    CHECKS = "checks"
    BANS = "bans"

#TODO decide to stick with a string or enum only for table selection. Currently all function treat table as a string.

class PendingDataManager():

    def __init__(self, db_path: str = "pending.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.cursor = self.conn.cursor()

        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS checks (
            msgID TEXT PRIMARY KEY,
            sha256 TEXT NOT NULL,
            embedding BLOB NOT NULL,
            time TEXT NOT NULL,
            messageID INT NOT NULL,
            channelID INT NOT NULL,
            userID INT NOT NULL
        )
        """)
        self.conn.commit()

        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS bans (
            msgID TEXT PRIMARY KEY,
            time TEXT NOT NULL,
            userID INT NOT NULL
        )
        """)
        self.conn.commit()

    @staticmethod
    def _serialize_embedding(embedding: np.ndarray) -> bytes:
        return embedding.astype(np.float32).tobytes()

    @staticmethod
    def _deserialize_embedding(blob: bytes) -> np.ndarray:
        return np.frombuffer(blob, dtype=np.float32)

    def tableIdentify(self, table) -> str:
        if isinstance(table, Tables):
            return table.name.lower()
        elif isinstance(table, str):
            return table.lower()
        else:
            return ""

    def exists(self, table, msgID: int) -> bool:
        selectedTable: str = self.tableIdentify(table)
        if not selectedTable:
            return False

        self.cursor.execute(
            f"SELECT 1 FROM {selectedTable} WHERE msgID = ?",
            (msgID,)
        )
        return self.cursor.fetchone() is not None

    def submitPending(self, table, dataDict: dict) -> bool:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return False

        msgID = dataDict["msgID"]
        time = dataDict["time"]
        userID = dataDict["userID"]

        if self.exists(table, msgID):
            return False

        match(selectedTable):
            case "checks":
                sha256 = dataDict["sha256"]
                embedding = dataDict["embedding"]
                messageID = dataDict["messageID"]
                channelID = dataDict["channelID"]

                embedding = embedding.astype(np.float32)

                self.cursor.execute("""
                INSERT INTO checks (
                    msgID,
                    sha256,
                    embedding,
                    time,
                    messageID,
                    channelID,
                    userID
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(msgID),
                    sha256,
                    self._serialize_embedding(embedding),
                    time,
                    messageID,
                    channelID,
                    userID
                ))

            case "bans":
                self.cursor.execute("""
                INSERT INTO bans (
                    msgID,
                    time,
                    userID
                )
                VALUES (?, ?, ?)
                """, (
                    msgID,
                    time,
                    userID
                ))

        self.conn.commit()
        return True

    def get(self, table, msgID: str) -> dict:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return {}

        match(selectedTable):
            case "checks":
                self.cursor.execute("""
                SELECT
                    msgID,
                    sha256,
                    embedding,
                    time,
                    messageID,
                    channelID,
                    userID
                FROM checks
                WHERE msgID = ?
                """, (msgID,))

                row = self.cursor.fetchone()

                if row is None:
                    return {}

                return {
                    "msgID": row[0],
                    "sha256" : row[1],
                    "embedding": self._deserialize_embedding(row[2]),
                    "time": row[3],
                    "messageID": row[4],
                    "channelID" : row[5],
                    "userID" : row[6]
                }
            case "bans":
                self.cursor.execute("""
                SELECT
                    msgID,
                    time,
                    userID
                FROM bans
                WHERE msgID = ?
                """, (msgID,))

                row = self.cursor.fetchone()

                if row is None:
                    return {}

                return {
                    "msgID": row[0],
                    "time": row[1],
                    "userID" : row[2]
                }
        
        return {}


    def count(self, table) -> int:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return -1

        self.cursor.execute(
            f"SELECT COUNT(*) FROM {selectedTable}"
        )
        return self.cursor.fetchone()[0]


    def fetchAll(self, table) -> list:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return []

        match(selectedTable):
            case "checks":
                self.cursor.execute("""
                SELECT
                    msgID,
                    sha256,
                    embedding,
                    time,
                    messageID,
                    channelID,
                    userID
                FROM checks
                """)

                rows = self.cursor.fetchall()

                return [
                    {
                        "msgID": row[0],
                        "sha256": row[1],
                        "embedding": self._deserialize_embedding(row[2]),
                        "time": row[3],
                        "messageID": row[4],
                        "channelID" : row[5],
                        "userID" : row[6]
                    }
                    for row in rows
                ]
            case "bans":
                self.cursor.execute("""
                SELECT
                    msgID,
                    time,
                    userID
                FROM bans
                """)

                rows = self.cursor.fetchall()

                return [
                    {
                        "msgID": row[0],
                        "time": row[1],
                        "userID" : row[2]
                    }
                    for row in rows
                ]
        return []

    def deleteEntry(self, table, msgID:str) -> dict:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return None

        dbSizeBefore = self.count(table)

        self.cursor.execute(f"""
        DELETE FROM {selectedTable} WHERE msgID = ?
        """, (msgID,))
        self.conn.commit()

        return {
            "before" : dbSizeBefore,
            "after" : self.count(table)
        }

    def deleteTable(self, table) -> bool:
        selectedTable = self.tableIdentify(table)
        if not selectedTable:
            return False

        self.cursor.execute(f"""
        DELETE FROM {selectedTable};
        """)
        self.conn.commit()

        self.cursor.execute("VACUUM;")
        return True

    def close(self) -> None:
        self.conn.close()

    def __len__(self) -> int:
        total = 0
        for table in Tables:
            total += self.count(table)
        return total

    async def cleanup(self) -> None:
        for table in Tables:
            resultList = self.fetchAll(table)
            if not resultList or len(resultList) == 0: # Code Review 1-5
                continue
            
            toDelete = []
            for pending in resultList:
                if not hasDaysPassed(datetime.fromisoformat(pending["time"]), days=globals.configDict["PendingKeepDays"]):
                    continue

                globals.logger.info(f"Pending has expired: msgID: {pending["msgID"]}")
                messageObj = await getMessage(globals.SERVER_ID, globals.CHANNEL_ID, pending["msgID"])
                if messageObj:
                    await messageObj.delete()

                toDelete.append(pending["msgID"])

            if len(toDelete) != 0:
                for key in toDelete:
                    self.deleteEntry(table, key)


if __name__ == "__main__":
    import os

    testDB = PendingDataManager("test.db")

    print(testDB.tableIdentify(Tables.BANS))

    print(testDB.submitPending(Tables.BANS, {"msgID" : "10000",  "time" : "timeDate", "userID" : 1000}))

    print(testDB.fetchAll(Tables.BANS))

    print(testDB.deleteEntry(Tables.BANS, "10000"))

    print(testDB.fetchAll(Tables.BANS))

    os.remove("test.db")