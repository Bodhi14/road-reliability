import os

TZ = "Asia/Kolkata"
INTERVAL_MIN = 10
HORIZON_MIN = 30
THRESHOLD = 1.5

CORRIDORS = {
    "em_bypass": ("22.5937,88.3879", "22.4631,88.3935"),
    "ajc_bose_road": ("22.5488,88.3323", "22.5626,88.3683"),
    "bt_road": ("22.6015,88.3736", "22.6550,88.3575"),
    "diamond_harbour_road": ("22.5364,88.3242", "22.4519,88.3029"),
}

DATA_PATH = os.getenv("DATA_PATH", "data/readings.csv")
MONGO_URI = os.getenv("MONGO_URI")
TOMTOM_KEY = os.getenv("TOMTOM_KEY")
