import os

from pathlib import Path
from datetime import datetime, timedelta, UTC
from logging import Logger, getLogger
from json import load, dump, JSONDecodeError

import globals

logger: Logger = getLogger(globals.LOGGER_NAME)

#Strings
def limitString(msg: str, maxLength: int, end:str="...") -> list[str]:
    if len(msg) >= maxLength + 2:
        return msg[:maxLength - (len(end) + 3)].rsplit(" ", 1)[0] + end
    return msg

def pageString(text: str, maxLength: int) -> list[str]:
    lines: list[str] = text.splitlines(keepends=True)
    pages: list[str] = []
    workingPage: str = ""

    for line in lines:
        lineLength = len(line)
        workPageLength = len(workingPage)

        if len(workingPage) >= maxLength:
            pages.append(workingPage)
            workingPage = ""

        else:
            workingPage += line

    return pages

#Json
def readJson(path, default=None) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            resultData = load(f)

            if not default is None:
                for defaultkey in default.keys():
                    if not defaultkey in resultData.keys():
                        resultData[defaultkey] = default[defaultkey]
                    
            return resultData
    except (FileNotFoundError, JSONDecodeError):
        return default if default is not None else {}

def writeJson(path: str, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        dump(data, f, indent=4, ensure_ascii=False)

def getFiles(folderPath: str, endWithFilter: str) -> list[str]:
    result: list[str] = []
    for filename in os.listdir(folderPath):
        filePath = os.path.join(folderPath, filename)

        if not os.path.isfile(filePath):
            continue
             
        if not filePath.endswith(endWithFilter):
            continue
   
        result.append(filePath)

    return result

def hasDaysPassed(startTime: datetime, days: int = 1) -> bool:
    return datetime.now(UTC) >= startTime + timedelta(days=days)

def dirCheck(path: str, create=True) -> bool:
    directory = Path(path)

    if directory.exists() and directory.is_dir():
        return True
    else:
        if create:
            directory.mkdir(parents=True, exist_ok=True)
            return True
        return False

def clamp(value:int, minValue:int, maxValue:int):
    return min(maxValue,  max(value, minValue))

def strContains(value: str, wordList: list[str]) -> bool:
    for word in wordList:
        if word in value:
            return True
    return False