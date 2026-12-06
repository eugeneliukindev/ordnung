import logging
import re

PATTERN = re.compile(r"\d+")


def parse(text):
    logger.debug("parse %s", text)
    return PATTERN.findall(text)


logger = logging.getLogger(__name__)
