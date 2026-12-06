import logging
import re

logger = logging.getLogger(__name__)


PATTERN = re.compile(r"\d+")


def parse(text):
    logger.debug("parse %s", text)
    return PATTERN.findall(text)
