import os

from pathlib import Path
from logging import Logger, getLogger

import globals

logger: Logger = getLogger(globals.LOGGER_NAME)

def loadImageFolder(folderPath: str) -> None:
    for filename in os.listdir(folderPath):
        filePath = os.path.join(folderPath, filename)
        if not os.path.isfile(filePath):
            continue

        correctFormat = False
        for ext in globals.IMG_EXTENSIONS:
            if filename.endswith(ext):
                correctFormat = True
                break

        if not correctFormat:
            continue

        try:
            imageData = None
            with open(filePath, "rb") as f:
                imageData = f.read()

            sha, emb = globals.calcImageHashFunc(imageData)
            if globals.databaseManager.add(sha, emb):
                logger.info(f"Image added to database: {filename}")

                if not globals.configDict["Debug"]:#To prevent images being deleted and lost while in development.
                    os.remove(filePath)
                    logger.warning(f"Image deleted {filePath}")
            else:
                logger.warning(f"Failed to add {filename} to the database...")
        except Exception as e:
            logger.error(f"Failed to process image: {filename} | {e}")