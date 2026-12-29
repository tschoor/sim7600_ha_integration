"""Konstanten für die SIM7600 Integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "sim7600"
CONF_SERIAL_PORT = "serial_port"
CONF_BAUD_RATE = "baud_rate"
CONF_POLLING_INTERVAL = "polling_interval"
CONF_GNSS_INTERVAL = "gnss_interval"
CONF_DEBUG_MODE = "debug_mode"
CONF_DELETE_SMS = "delete_sms"
CONF_SYNC_LOCATION = "sync_location"
CONF_LOCATION_INTERVAL = "location_interval"
CONF_SEND_ATTEMPTS = "send_attempts"
CONF_DAILY_LIMIT = "daily_limit"
CONF_HISTORY_DAYS = "history_days"
CONF_BLOCK_EMERGENCY = "block_emergency"
CONF_NAME = "name"
CONF_NUMBER = "number"

SUBENTRY_RECIPIENT = "recipient"
EVENT_SMS_RECEIVED = f"{DOMAIN}_sms_received"

DEFAULT_BAUD = 115200
DEFAULT_POLLING_INTERVAL = 60  # seconds
DEFAULT_GNSS_INTERVAL = 300  # seconds
DEFAULT_SYNC_LOCATION = True
DEFAULT_LOCATION_INTERVAL = 30  # seconds
LOCATION_MIN_DISTANCE = 50  # meters, gegen GPS-Rauschen im Stand

DEFAULT_SEND_ATTEMPTS = 3
DEFAULT_DAILY_LIMIT = 20
DEFAULT_HISTORY_DAYS = 90
DEFAULT_BLOCK_EMERGENCY = True
MAX_HISTORY_ENTRIES = 2000
EMERGENCY_NUMBERS = frozenset({"110", "112", "911", "999"})
RETRY_PAUSE = 5  # Sekunden zwischen Sendeversuchen
PART_TIMEOUT = 3600  # Sekunden Wartezeit auf fehlende Teile
SIM_MIN_FREE = 5
